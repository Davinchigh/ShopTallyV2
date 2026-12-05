import { rootErrorHandlers } from "./instrument";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./styles.css";
import "./two-sides.css";

createRoot(document.getElementById("root")!, rootErrorHandlers).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
