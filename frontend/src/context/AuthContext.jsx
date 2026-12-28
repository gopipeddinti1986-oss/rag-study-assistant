import API from "../api/api";
import { useEffect, useState } from "react";
import { AuthContext } from "./authContextStore";

export function AuthProvider({ children }) {
  const [token, setToken] = useState(
    sessionStorage.getItem("token") || ""
  );

  const isAuthenticated = Boolean(token);

  const login = (jwtToken) => {
    sessionStorage.setItem("token", jwtToken);
    setToken(jwtToken);
  };

  useEffect(() => {
    localStorage.removeItem("token");
    const end = () => setToken("");
    window.addEventListener("session-ended", end);
    return () => window.removeEventListener("session-ended", end);
  }, []);

  const logout = async () => {
    try {
      await API.post("/auth/logout", null, { timeout: 10000 });
    } catch (error) {
      if (error.response?.status !== 401) {
        window.alert("Signed out in this tab only. Other sessions may remain active until they expire.");
      }
    }
    if (sessionStorage.getItem("token") !== token) return;
    sessionStorage.removeItem("token");
    setToken("");
  };

  return (
    <AuthContext.Provider
      value={{
        token,
        isAuthenticated,
        login,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
