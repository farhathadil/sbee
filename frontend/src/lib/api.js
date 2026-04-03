import axios from "axios";

const AUTH_TOKEN_KEY = "sbee-auth-token";

function resolveApiBaseUrl() {
  const envBaseUrl = import.meta.env.VITE_API_BASE_URL;
  if (envBaseUrl) {
    return envBaseUrl;
  }

  if (typeof window === "undefined") {
    return "/";
  }

  if (window.location.port === "5173") {
    return "/";
  }

  return `${window.location.protocol}//${window.location.hostname}:8000/`;
}

const api = axios.create({
  baseURL: resolveApiBaseUrl(),
  timeout: 20000,
});

export function getStoredToken() {
  return window.localStorage.getItem(AUTH_TOKEN_KEY);
}


export function setStoredToken(token) {
  if (token) {
    window.localStorage.setItem(AUTH_TOKEN_KEY, token);
  } else {
    window.localStorage.removeItem(AUTH_TOKEN_KEY);
  }
}


api.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token) {
    config.headers = config.headers ?? {};
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export default api;
