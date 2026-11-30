"""
Medora 2.0 Hospital Management API Integration Service.
Server-side only: keeps Medora service credentials strictly in backend environment.
Never simulates bookings silently; surfaces real Medora availability/errors unless
explicitly running in controlled MEDORA_DEMO_FALLBACK=true mode (labeled DEMO ONLY).
"""

import asyncio
from datetime import datetime
import hashlib
import re
from typing import Any, Dict, List, Optional, Tuple
import httpx

from ..config.settings import get_settings
from .booking_nlu import parse_state_and_city


class MedoraError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 502,
        retryable: bool = False,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.retryable = retryable
        self.details = details or {}


# Server-side idempotency registry for confirmed booking intents (prevents duplicate submissions)
_BOOKING_IDEMPOTENCY_LOCKS: Dict[str, asyncio.Lock] = {}
_COMPLETED_IDEMPOTENT_BOOKINGS: Dict[str, Dict[str, Any]] = {}


def _extract_data(payload: Any) -> Any:
    if isinstance(payload, dict) and "success" in payload and "data" in payload:
        return payload["data"]
    return payload


def _parse_medora_error_message(resp: httpx.Response) -> str:
    try:
        data = resp.json()
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict):
                return str(err.get("message") or data.get("message") or f"HTTP {resp.status_code}")
            if isinstance(data.get("message"), list):
                return "; ".join(str(x) for x in data["message"])
            if data.get("message"):
                return str(data["message"])
    except Exception:
        pass
    return f"Medora API returned HTTP {resp.status_code}"


def _mask_phone(phone: Optional[str]) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) >= 4:
        return f"XXXXXX{digits[-4:]}"
    return "on file"


class MedoraService:
    def __init__(self) -> None:
        self._auth_lock = asyncio.Lock()
        self._access_token: Optional[str] = None
        self._refresh_token: Optional[str] = None
        self._token_expires_at: float = 0.0
        self._active_org_id: Optional[int] = None

    def is_configured(self) -> bool:
        s = get_settings()
        return bool(
            (s.MEDORA_ACCESS_TOKEN and s.MEDORA_ACCESS_TOKEN.strip())
            or (s.MEDORA_SERVICE_EMAIL.strip() and s.MEDORA_SERVICE_PASSWORD.strip())
        )

    def _base_url(self) -> str:
        return get_settings().MEDORA_API_BASE_URL.rstrip("/")

    async def _login_sync_lock(self, force_refresh: bool = False) -> str:
        s = get_settings()
        if s.MEDORA_ACCESS_TOKEN and s.MEDORA_ACCESS_TOKEN.strip() and not force_refresh:
            return s.MEDORA_ACCESS_TOKEN.strip()

        if not (s.MEDORA_SERVICE_EMAIL.strip() and s.MEDORA_SERVICE_PASSWORD.strip()):
            raise MedoraError(
                code="MEDORA_AUTH_UNCONFIGURED",
                message="Medora backend service credentials are not configured.",
                status_code=503,
                retryable=False,
            )

        now = asyncio.get_event_loop().time()
        if self._access_token and not force_refresh and now < (self._token_expires_at - 45):
            return self._access_token

        async with self._auth_lock:
            now = asyncio.get_event_loop().time()
            if self._access_token and not force_refresh and now < (self._token_expires_at - 45):
                return self._access_token

            async with httpx.AsyncClient(timeout=s.MEDORA_TIMEOUT_SECONDS) as client:
                # Try refresh first if available
                if self._refresh_token and not force_refresh:
                    try:
                        r_ref = await client.post(
                            f"{self._base_url()}/auth/refresh",
                            json={"refreshToken": self._refresh_token},
                        )
                        if r_ref.status_code == 200:
                            data = _extract_data(r_ref.json()) or {}
                            if data.get("accessToken"):
                                self._access_token = data["accessToken"]
                                self._refresh_token = data.get("refreshToken") or self._refresh_token
                                exp = float(data.get("expiresIn") or 900)
                                self._token_expires_at = asyncio.get_event_loop().time() + exp
                                return self._access_token
                    except Exception:
                        pass

                # Full login
                try:
                    resp = await client.post(
                        f"{self._base_url()}/auth/login",
                        json={
                            "email": s.MEDORA_SERVICE_EMAIL.strip(),
                            "password": s.MEDORA_SERVICE_PASSWORD,
                        },
                    )
                except httpx.TimeoutException as e:
                    raise MedoraError(
                        code="MEDORA_TIMEOUT",
                        message="Timed out connecting to Medora authentication.",
                        status_code=504,
                        retryable=True,
                    ) from e
                except httpx.HTTPError as e:
                    raise MedoraError(
                        code="MEDORA_UNAVAILABLE",
                        message="Could not reach Medora service.",
                        status_code=502,
                        retryable=True,
                    ) from e

                if resp.status_code in (401, 403):
                    raise MedoraError(
                        code="MEDORA_AUTH_FAILED",
                        message="Medora service authentication was rejected.",
                        status_code=502,
                        retryable=False,
                    )
                if resp.status_code >= 400:
                    raise MedoraError(
                        code="MEDORA_AUTH_ERROR",
                        message=_parse_medora_error_message(resp),
                        status_code=502,
                        retryable=False,
                    )

                data = _extract_data(resp.json()) or {}
                if data.get("mfaRequired"):
                    raise MedoraError(
                        code="MEDORA_MFA_REQUIRED",
                        message="Medora service account requires MFA; automated voice booking requires a non-MFA service role or pre-issued service token.",
                        status_code=503,
                        retryable=False,
                    )
                token = data.get("accessToken")
                if not token:
                    raise MedoraError(
                        code="MEDORA_AUTH_INVALID_RESPONSE",
                        message="Medora login response did not include an access token.",
                        status_code=502,
                        retryable=False,
                    )
                self._access_token = token
                self._refresh_token = data.get("refreshToken")
                exp = float(data.get("expiresIn") or 900)
                self._token_expires_at = asyncio.get_event_loop().time() + exp
                user = data.get("user") or {}
                if user.get("organizationId"):
                    self._active_org_id = int(user["organizationId"])
                return self._access_token

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Dict[str, Any]] = None,
        allow_safe_retry: bool = True,
        organization_id: Optional[int] = None,
    ) -> Any:
        s = get_settings()
        token = await self._login_sync_lock(force_refresh=False)

        if organization_id and self._active_org_id != organization_id:
            await self._switch_org(organization_id, token)
            token = self._access_token or token

        url = f"{self._base_url()}/{path.lstrip('/')}"
        attempts = 2 if (allow_safe_retry and method.upper() == "GET") else 1
        last_err: Optional[MedoraError] = None

        for attempt in range(attempts):
            try:
                async with httpx.AsyncClient(timeout=s.MEDORA_TIMEOUT_SECONDS) as client:
                    resp = await client.request(
                        method=method.upper(),
                        url=url,
                        params=params,
                        json=json_body,
                        headers={
                            "Authorization": f"Bearer {token}",
                            "Accept": "application/json",
                        },
                    )
            except httpx.TimeoutException as e:
                last_err = MedoraError(
                    code="MEDORA_TIMEOUT",
                    message="Medora service request timed out.",
                    status_code=504,
                    retryable=(method.upper() == "GET"),
                )
                if attempt + 1 < attempts:
                    await asyncio.sleep(0.35)
                    continue
                raise last_err from e
            except httpx.HTTPError as e:
                last_err = MedoraError(
                    code="MEDORA_UNAVAILABLE",
                    message="Medora service is temporarily unreachable.",
                    status_code=502,
                    retryable=(method.upper() == "GET"),
                )
                if attempt + 1 < attempts:
                    await asyncio.sleep(0.35)
                    continue
                raise last_err from e

            if resp.status_code == 401 and attempt == 0 and allow_safe_retry:
                # Re-authenticate once cleanly on expired JWT for safe idempotent reads
                token = await self._login_sync_lock(force_refresh=True)
                if organization_id and self._active_org_id != organization_id:
                    await self._switch_org(organization_id, token)
                    token = self._access_token or token
                continue

            if resp.status_code in (401, 403):
                raise MedoraError(
                    code="MEDORA_UNAUTHORIZED",
                    message=_parse_medora_error_message(resp),
                    status_code=resp.status_code,
                    retryable=False,
                )
            if resp.status_code == 404:
                raise MedoraError(
                    code="MEDORA_NOT_FOUND",
                    message=_parse_medora_error_message(resp),
                    status_code=404,
                    retryable=False,
                )
            if resp.status_code in (400, 409, 422):
                raise MedoraError(
                    code="MEDORA_VALIDATION_OR_CONFLICT",
                    message=_parse_medora_error_message(resp),
                    status_code=resp.status_code,
                    retryable=False,
                )
            if resp.status_code >= 500:
                raise MedoraError(
                    code="MEDORA_SERVER_ERROR",
                    message=_parse_medora_error_message(resp),
                    status_code=502,
                    retryable=(method.upper() == "GET"),
                )

            return _extract_data(resp.json())

        if last_err:
            raise last_err
        return None

    async def _switch_org(self, organization_id: int, token: str) -> None:
        s = get_settings()
        try:
            async with httpx.AsyncClient(timeout=s.MEDORA_TIMEOUT_SECONDS) as client:
                resp = await client.post(
                    f"{self._base_url()}/auth/switch-organization",
                    json={"organizationId": organization_id},
                    headers={"Authorization": f"Bearer {token}"},
                )
                if resp.status_code < 400:
                    data = _extract_data(resp.json()) or {}
                    if data.get("accessToken"):
                        self._access_token = data["accessToken"]
                        self._refresh_token = data.get("refreshToken") or self._refresh_token
                    self._active_org_id = organization_id
        except Exception:
            pass

    async def get_health_and_status(self) -> Dict[str, Any]:
        s = get_settings()
        health_ok = False
        medora_version = None
        try:
            async with httpx.AsyncClient(timeout=min(5.0, s.MEDORA_TIMEOUT_SECONDS)) as client:
                r = await client.get(f"{self._base_url()}/health")
                if r.status_code == 200:
                    body = _extract_data(r.json()) or {}
                    health_ok = body.get("status") == "ok"
                    medora_version = body.get("version")
        except Exception:
            health_ok = False

        return {
            "medora_api_base": self._base_url(),
            "medora_reachable": health_ok,
            "medora_version": medora_version,
            "service_auth_configured": self.is_configured(),
            "demo_fallback_enabled": bool(s.MEDORA_DEMO_FALLBACK),
            "supports_public_directory_without_auth": False,
        }

    def _enrich_hospital_location(
        self,
        branch: Dict[str, Any],
        org: Optional[Dict[str, Any]] = None,
        org_settings: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        org = org or {}
        org_settings = org_settings or {}
        address_parts = [
            str(branch.get("address") or ""),
            str(branch.get("city") or ""),
            str(branch.get("state") or ""),
            str(branch.get("name") or ""),
            str(org_settings.get("address") or ""),
            str(org.get("name") or ""),
        ]
        combined_text = " ".join(p for p in address_parts if p).strip()
        inferred_state, inferred_city = parse_state_and_city(combined_text)

        state_val = str(branch.get("state") or org.get("state") or inferred_state or "").strip()
        city_val = str(branch.get("city") or org.get("city") or inferred_city or "").strip()
        tz = str(
            branch.get("timezone")
            or org_settings.get("defaultTimezone")
            or "Asia/Kolkata"
        )
        return {
            "branch_id": branch.get("id"),
            "organization_id": branch.get("organizationId") or org.get("id"),
            "name": branch.get("name") or org.get("name") or "Hospital Branch",
            "organization_name": org.get("name") or branch.get("name") or "",
            "city": city_val,
            "state": state_val,
            "address": str(branch.get("address") or org_settings.get("address") or "").strip(),
            "phone": str(branch.get("phone") or org_settings.get("phone") or "").strip(),
            "timezone": tz,
            "currency": str(org_settings.get("defaultCurrency") or "INR"),
            "is_demo_simulated": False,
        }

    async def list_hospitals(
        self,
        state: Optional[str] = None,
        city: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Discover active hospital branches from Medora dynamically.
        Because Medora does not support ?state= or ?city= query filters on /branches or /organizations,
        state/city filtering is performed accurately on returned Medora metadata.
        """
        hospitals: List[Dict[str, Any]] = []
        orgs_by_id: Dict[str, Dict[str, Any]] = {}
        seen_branch_ids = set()

        # 1. Fetch ONLY organizations where the authenticated service user holds membership
        try:
            orgs_raw = await self._request("GET", "/organizations/my-organizations")
            raw_list = orgs_raw if isinstance(orgs_raw, list) else (orgs_raw.get("data", []) if isinstance(orgs_raw, dict) else [])
            for item in raw_list:
                org_obj = item.get("organization") if isinstance(item, dict) and isinstance(item.get("organization"), dict) else item
                if isinstance(org_obj, dict) and org_obj.get("id") is not None:
                    orgs_by_id[str(org_obj["id"])] = org_obj
        except MedoraError as e:
            if e.code in ("MEDORA_AUTH_UNCONFIGURED", "MEDORA_AUTH_FAILED", "MEDORA_TIMEOUT", "MEDORA_UNAVAILABLE"):
                raise

        # 2. Fetch authorized branches directly via /branches/my-branches (avoids 403 cross-branch access)
        try:
            my_br_raw = await self._request("GET", "/branches/my-branches")
            my_branches = my_br_raw if isinstance(my_br_raw, list) else (my_br_raw.get("data", []) if isinstance(my_br_raw, dict) else [])
            for br in my_branches:
                if br.get("isActive") is False or br.get("active") is False:
                    continue
                bid = br.get("id")
                if bid in seen_branch_ids:
                    continue
                seen_branch_ids.add(bid)
                org_obj = orgs_by_id.get(str(br.get("organizationId") or "")) or {}
                org_settings = org_obj.get("settings") if isinstance(org_obj.get("settings"), dict) else {}
                hospitals.append(self._enrich_hospital_location(br, org_obj, org_settings))
        except MedoraError:
            pass

        # 3. If my-branches was empty, enumerate branches only within member organizations
        if not hospitals and orgs_by_id:
            for org_id, org in list(orgs_by_id.items())[:20]:
                org_settings = org.get("settings") if isinstance(org.get("settings"), dict) else {}
                if not org_settings:
                    try:
                        settings_raw = await self._request("GET", f"/organizations/{org_id}/settings")
                        if isinstance(settings_raw, dict):
                            org_settings = settings_raw
                    except MedoraError:
                        org_settings = {}

                try:
                    br_raw = await self._request("GET", f"/organizations/{org_id}/branches")
                    branches = br_raw if isinstance(br_raw, list) else (br_raw.get("data", []) if isinstance(br_raw, dict) else [])
                except MedoraError:
                    branches = []

                for br in branches:
                    if br.get("isActive") is False or br.get("active") is False:
                        continue
                    bid = br.get("id")
                    if bid in seen_branch_ids:
                        continue
                    seen_branch_ids.add(bid)
                    hospitals.append(self._enrich_hospital_location(br, org, org_settings))

        # 4. Single-tenant fallback /branches scoped strictly to active JWT workspace
        if not hospitals:
            br_raw = await self._request("GET", "/branches", params={"includeInactive": "false"})
            branches = br_raw if isinstance(br_raw, list) else (br_raw.get("data", []) if isinstance(br_raw, dict) else [])
            hosp_settings: Dict[str, Any] = {}
            try:
                hs = await self._request("GET", "/settings/hospital")
                if isinstance(hs, dict):
                    hosp_settings = hs
            except MedoraError:
                hosp_settings = {}
            for br in branches:
                if br.get("isActive") is False or br.get("active") is False:
                    continue
                bid = br.get("id")
                if bid in seen_branch_ids:
                    continue
                seen_branch_ids.add(bid)
                hospitals.append(self._enrich_hospital_location(br, None, hosp_settings))

        # Apply state & city filtering without inventing any rows
        filtered = hospitals
        if state:
            st_low = state.strip().lower()
            filtered = [
                h for h in filtered
                if st_low in (h.get("state") or "").lower()
                or st_low in (h.get("address") or "").lower()
                or st_low in (h.get("name") or "").lower()
            ]
        if city:
            ct_low = city.strip().lower()
            city_matches = [
                h for h in filtered
                if ct_low in (h.get("city") or "").lower()
                or ct_low in (h.get("address") or "").lower()
                or ct_low in (h.get("name") or "").lower()
            ]
            if city_matches:
                filtered = city_matches

        return filtered

    async def list_departments(
        self,
        branch_id: Optional[int] = None,
        organization_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        raw = await self._request("GET", "/departments", organization_id=organization_id)
        depts: List[Dict[str, Any]] = []
        if isinstance(raw, dict):
            for d in raw.get("departments") or []:
                depts.append({
                    "id": d.get("id"),
                    "name": d.get("name"),
                    "description": d.get("description") or "",
                    "doctor_count": int(d.get("doctorCount") or 0),
                })
            for u in raw.get("unlisted") or []:
                if isinstance(u, str) and u.strip():
                    depts.append({"id": None, "name": u.strip(), "description": "", "doctor_count": 0})
                elif isinstance(u, dict) and u.get("name"):
                    depts.append({
                        "id": u.get("id"),
                        "name": str(u["name"]),
                        "description": "",
                        "doctor_count": int(u.get("doctorCount") or 0),
                    })
        elif isinstance(raw, list):
            for d in raw:
                if isinstance(d, dict) and d.get("name"):
                    depts.append({
                        "id": d.get("id"),
                        "name": d["name"],
                        "description": d.get("description") or "",
                        "doctor_count": int(d.get("doctorCount") or 0),
                    })

        # If a specific branch was selected, cross-check doctors in that branch so we only
        # surface departments that actually have doctors or active listings when branch filtering is possible.
        if branch_id is not None:
            branch_docs = await self.list_doctors(branch_id=branch_id, organization_id=organization_id)
            doc_depts = {str(doc.get("department") or "").strip().lower() for doc in branch_docs if doc.get("department")}
            if doc_depts:
                matching = [d for d in depts if str(d.get("name") or "").strip().lower() in doc_depts]
                for dep_name in sorted(doc_depts):
                    if not any(str(d.get("name") or "").strip().lower() == dep_name for d in matching):
                        matching.append({"id": None, "name": dep_name.title(), "description": "", "doctor_count": 0})
                if matching:
                    return matching

        return depts

    async def list_doctors(
        self,
        branch_id: Optional[int] = None,
        department: Optional[str] = None,
        query: Optional[str] = None,
        organization_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        params: Dict[str, Any] = {"limit": 50, "page": 1}
        if branch_id is not None:
            params["branchId"] = branch_id
        if query:
            params["q"] = query.strip()

        raw = await self._request("GET", "/doctors", params=params, organization_id=organization_id)
        items: List[Dict[str, Any]] = []
        if isinstance(raw, dict):
            items = raw.get("items") or raw.get("data") or []
        elif isinstance(raw, list):
            items = raw

        out: List[Dict[str, Any]] = []
        dept_filter = (department or "").strip().lower()
        for doc in items:
            doc_dept = str(doc.get("department") or "").strip()
            if dept_filter and dept_filter not in doc_dept.lower():
                continue
            fee = doc.get("consultationFee") or doc.get("fee") or None
            out.append({
                "id": doc.get("id"),
                "name": doc.get("name") or "Doctor",
                "department": doc_dept or "General",
                "branch_id": doc.get("branchId") or branch_id,
                "fee": fee,
                "upcoming_appointments": int(doc.get("upcomingAppointments") or 0),
                "is_demo_simulated": False,
            })
        return out

    async def get_free_slots(
        self,
        date_str: str,
        doctor_id: int,
        branch_id: Optional[int] = None,
        organization_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        params: Dict[str, Any] = {
            "date": date_str,
            "doctorId": doctor_id,
        }
        if branch_id is not None:
            params["branchId"] = branch_id

        raw = await self._request(
            "GET",
            "/appointments/free-slots",
            params=params,
            organization_id=organization_id,
        )
        slots_raw = raw if isinstance(raw, list) else (raw.get("slots") or raw.get("data") or [] if isinstance(raw, dict) else [])
        out: List[Dict[str, Any]] = []
        for s in slots_raw:
            if isinstance(s, dict) and s.get("start"):
                out.append({
                    "start": str(s["start"]),
                    "minutes": int(s.get("minutes") or 15),
                    "is_demo_simulated": False,
                })
        return sorted(out, key=lambda x: x["start"])

    async def lookup_patient_verified(
        self,
        phone: str,
        name: str,
        branch_id: Optional[int] = None,
        organization_id: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Look up patient cleanly by phone + name match.
        Never exposes unverified/cross-patient PII in voice transcripts or responses.
        """
        clean_phone = re.sub(r"\D", "", phone or "")[-10:]
        clean_name = (name or "").strip().lower()
        if not clean_phone or not clean_name:
            return None

        candidates: List[Dict[str, Any]] = []
        try:
            dup_params: Dict[str, Any] = {"phone": clean_phone}
            if branch_id is not None:
                dup_params["branchId"] = branch_id
            dup_raw = await self._request(
                "GET",
                "/patients/check-duplicates",
                params=dup_params,
                organization_id=organization_id,
            )
            if isinstance(dup_raw, list):
                candidates.extend(dup_raw)
            elif isinstance(dup_raw, dict):
                for key in ("matches", "duplicates", "patients", "data"):
                    if isinstance(dup_raw.get(key), list):
                        candidates.extend(dup_raw[key])
        except MedoraError:
            candidates = []

        if not candidates:
            q_params: Dict[str, Any] = {"q": clean_phone, "limit": 10}
            if branch_id is not None:
                q_params["branchId"] = branch_id
            list_raw = await self._request(
                "GET",
                "/patients",
                params=q_params,
                organization_id=organization_id,
            )
            if isinstance(list_raw, dict):
                candidates = list_raw.get("data") or list_raw.get("items") or []
            elif isinstance(list_raw, list):
                candidates = list_raw

        name_parts = {p for p in re.split(r"\s+", clean_name) if len(p) >= 2}
        for pat in candidates:
            pat_phone = re.sub(r"\D", "", str(pat.get("phone") or ""))[-10:]
            pat_name = str(pat.get("name") or "").strip().lower()
            if pat_phone == clean_phone and pat_name:
                # Require strong name alignment so a wrong phone digit never links another person
                if clean_name == pat_name or (name_parts and all(p in pat_name for p in name_parts)):
                    return {
                        "patient_id": pat.get("id") or pat.get("patientId"),
                        "mrn": pat.get("patientId") or pat.get("mrn"),
                        "name": pat.get("name"),
                        "masked_phone": _mask_phone(clean_phone),
                        "verified": True,
                    }
        return None

    async def register_patient(
        self,
        name: str,
        phone: Optional[str] = None,
        birthdate: Optional[str] = None,
        sex: Optional[str] = None,
        city: Optional[str] = None,
        branch_id: Optional[int] = None,
        organization_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"name": name.strip()}
        if phone:
            payload["phone"] = re.sub(r"\D", "", phone)[-10:]
        if birthdate:
            payload["birthdate"] = birthdate
        if sex in ("male", "female", "other"):
            payload["sex"] = sex
        if city:
            payload["city"] = city
        if branch_id is not None:
            payload["branchId"] = branch_id

        created = await self._request(
            "POST",
            "/patients",
            json_body=payload,
            allow_safe_retry=False,
            organization_id=organization_id,
        )
        if not isinstance(created, dict) or not (created.get("id") or created.get("patientId")):
            raise MedoraError(
                code="MEDORA_PATIENT_CREATE_FAILED",
                message="Patient registration did not return a valid patient record.",
                status_code=502,
                retryable=False,
            )
        return {
            "patient_id": created.get("id") or created.get("patientId"),
            "mrn": created.get("patientId") or created.get("mrn"),
            "name": created.get("name") or name.strip(),
            "masked_phone": _mask_phone(phone),
            "verified": True,
        }

    async def _reconcile_existing_booking(
        self,
        patient_id: Any,
        doctor_id: int,
        date_str: str,
        start_time: str,
        branch_id: Optional[int] = None,
        organization_id: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        params: Dict[str, Any] = {
            "date": date_str,
            "doctor": doctor_id,
            "patient": patient_id,
            "limit": 20,
        }
        if branch_id is not None:
            params["branchId"] = branch_id
        try:
            raw = await self._request(
                "GET",
                "/appointments",
                params=params,
                organization_id=organization_id,
            )
        except MedoraError:
            return None

        rows = raw.get("data", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
        for appt in rows:
            status_val = str(appt.get("status") or "").lower()
            if status_val in ("cancelled", "no_show", "no show"):
                continue
            stime = str(appt.get("sTime") or appt.get("timeSlot") or "")
            if str(appt.get("doctorId")) == str(doctor_id) and str(appt.get("patientId")) == str(patient_id):
                if start_time in stime or not stime:
                    return appt
        return None

    async def create_appointment_safe(
        self,
        *,
        patient_id: Any,
        doctor_id: int,
        date_str: str,
        start_time: str,
        minutes: int = 15,
        department: Optional[str] = None,
        reason: Optional[str] = None,
        branch_id: Optional[int] = None,
        organization_id: Optional[int] = None,
        idempotency_key: str,
    ) -> Dict[str, Any]:
        """
        Safely book an appointment in Medora:
        1. Serialize per idempotency_key to stop duplicate clicks / double confirmations.
        2. Reconcile existing Medora appointments before booking.
        3. Revalidate slot right before POST /appointments.
        4. Never blindly retry POST on uncertain timeout; reconcile via GET /appointments instead.
        """
        key_hash = hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest()
        lock = _BOOKING_IDEMPOTENCY_LOCKS.setdefault(key_hash, asyncio.Lock())

        async with lock:
            if key_hash in _COMPLETED_IDEMPOTENT_BOOKINGS:
                cached = dict(_COMPLETED_IDEMPOTENT_BOOKINGS[key_hash])
                cached["deduplicated"] = True
                return cached

            # Check Medora first in case an earlier request succeeded
            existing = await self._reconcile_existing_booking(
                patient_id, doctor_id, date_str, start_time, branch_id, organization_id
            )
            if existing:
                res = self._format_appointment_response(existing)
                res["deduplicated"] = True
                _COMPLETED_IDEMPOTENT_BOOKINGS[key_hash] = res
                return res

            # Step 1: Slot revalidation
            slots = await self.get_free_slots(
                date_str=date_str,
                doctor_id=doctor_id,
                branch_id=branch_id,
                organization_id=organization_id,
            )
            if not any(s.get("start") == start_time for s in slots):
                raise MedoraError(
                    code="MEDORA_SLOT_UNAVAILABLE",
                    message=f"The {start_time} slot on {date_str} is no longer available.",
                    status_code=409,
                    retryable=False,
                    details={"available_slots": slots},
                )

            payload: Dict[str, Any] = {
                "patient": patient_id,
                "doctor": doctor_id,
                "date": date_str,
                "start": start_time,
                "minutes": minutes,
                "priority": "NORMAL",
                "status": "scheduled",
            }
            if department:
                payload["department"] = department
            if reason:
                payload["reason"] = reason[:500]
            if branch_id is not None:
                payload["branchId"] = branch_id

            try:
                created = await self._request(
                    "POST",
                    "/appointments",
                    json_body=payload,
                    allow_safe_retry=False,
                    organization_id=organization_id,
                )
            except MedoraError as err:
                # Reconcile BEFORE reporting failure if the outcome was uncertain (timeout/5xx)
                if err.code in ("MEDORA_TIMEOUT", "MEDORA_UNAVAILABLE", "MEDORA_SERVER_ERROR"):
                    reconciled = await self._reconcile_existing_booking(
                        patient_id, doctor_id, date_str, start_time, branch_id, organization_id
                    )
                    if reconciled:
                        res = self._format_appointment_response(reconciled)
                        _COMPLETED_IDEMPOTENT_BOOKINGS[key_hash] = res
                        return res
                raise

            if not isinstance(created, dict) or not created.get("id"):
                raise MedoraError(
                    code="MEDORA_BOOKING_INVALID_RESPONSE",
                    message="Medora did not return an appointment confirmation ID.",
                    status_code=502,
                    retryable=False,
                )

            formatted = self._format_appointment_response(created)
            _COMPLETED_IDEMPOTENT_BOOKINGS[key_hash] = formatted
            return formatted

    def _format_appointment_response(self, appt: Dict[str, Any]) -> Dict[str, Any]:
        doc = appt.get("doctor") or {}
        pat = appt.get("patient") or {}
        return {
            "appointment_id": appt.get("id"),
            "reference": appt.get("tokenNumber") or appt.get("queueNumber") or appt.get("tokenNo") or str(appt.get("id")),
            "status": appt.get("status") or "scheduled",
            "date": appt.get("date"),
            "time_slot": appt.get("timeSlot") or appt.get("sTime"),
            "start": appt.get("sTime"),
            "end": appt.get("eTime"),
            "department": appt.get("department") or doc.get("department"),
            "branch_id": appt.get("branchId"),
            "doctor_id": appt.get("doctorId") or doc.get("id"),
            "doctor_name": doc.get("name"),
            "patient_id": appt.get("patientId") or pat.get("id"),
            "patient_name": pat.get("name"),
            "deduplicated": False,
            "is_demo_simulated": False,
        }

    async def get_appointment_status(
        self,
        appointment_id: int,
        expected_patient_id: Optional[Any] = None,
        organization_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        raw = await self._request(
            "GET",
            f"/appointments/{appointment_id}",
            organization_id=organization_id,
        )
        if not isinstance(raw, dict):
            raise MedoraError("MEDORA_NOT_FOUND", "Appointment not found.", 404)
        formatted = self._format_appointment_response(raw)
        if expected_patient_id is not None and str(formatted.get("patient_id")) != str(expected_patient_id):
            raise MedoraError(
                "MEDORA_FORBIDDEN_APPOINTMENT",
                "You are not authorized to view this appointment.",
                403,
            )
        return formatted


medora_service = MedoraService()
