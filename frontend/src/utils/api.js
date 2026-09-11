import axios from "axios";
import { useStore } from "../store/useStore";

// Initialize Axios client pointing to our FastAPI server
const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://localhost:8000",
});

// Interceptor to inject Supabase JWT into Authorization headers
api.interceptors.request.use(
  (config) => {
    const token = useStore.getState().token;
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Interceptor to format API errors consistently
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const errData = error.response?.data;
    const formattedError = {
      message: errData?.detail || errData?.error || error.message || "An unexpected error occurred.",
      code: errData?.code || "UNKNOWN_ERROR",
      status: error.response?.status || 500
    };
    return Promise.reject(formattedError);
  }
);

export default api;
