import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import VoiceAwaaz from "./pages/VoiceAwaaz";
import SevasetuLanding from "./pages/SevasetuLanding";

const App = () => (
  <TooltipProvider>
    <Toaster />
    <Sonner />
    <BrowserRouter
      future={{
        v7_startTransition: true,
        v7_relativeSplatPath: true,
      }}
    >
      <Routes>
        {/* Landing page — premium entry point */}
        <Route path="/" element={<SevasetuLanding />} />

        {/* Voice experience — existing working flow */}
        <Route path="/awaaz" element={<VoiceAwaaz initialStage="welcome" />} />
        <Route path="/voice" element={<VoiceAwaaz initialStage="language" />} />

        {/* Fallback */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  </TooltipProvider>
);

export default App;
