import { Routes, Route } from "react-router-dom";

import UIProvider from "./context/UIProvider";
import Recovery from "./pages/Recovery";
import Login from "./pages/Login";
import Signup from "./pages/Signup";
import Dashboard from "./pages/Dashboard";

import ProtectedRoute from "./components/ProtectedRoute";

function App() {
  return (
    <UIProvider><Routes>
      <Route path="/forgot-password" element={<Recovery />} />
      <Route path="/reset-password" element={<Recovery key="reset" reset />} />

      <Route
        path="/*"
        element={
          <ProtectedRoute>
            <Dashboard />
          </ProtectedRoute>
        }
      />

      <Route
        path="/login"
        element={<Login />}
      />

      <Route
        path="/signup"
        element={<Signup />}
      />

    </Routes></UIProvider>
  );
}

export default App;
