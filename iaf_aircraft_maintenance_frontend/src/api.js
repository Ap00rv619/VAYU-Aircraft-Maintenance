import axios from "axios";
import { API_BASE_URL, API } from "./config";

const ACCESS_KEY = "vayu_access";
const REFRESH_KEY = "vayu_refresh";

export const tokenStore = {
  access: () => sessionStorage.getItem(ACCESS_KEY),
  refresh: () => sessionStorage.getItem(REFRESH_KEY),
  save: ({ access, refresh }) => {
    if (access) sessionStorage.setItem(ACCESS_KEY, access);
    if (refresh) sessionStorage.setItem(REFRESH_KEY, refresh);
  },
  clear: () => {
    sessionStorage.removeItem(ACCESS_KEY);
    sessionStorage.removeItem(REFRESH_KEY);
  }
};

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20000,
  headers: { "Content-Type": "application/json" }
});

api.interceptors.request.use((config) => {
  const token = tokenStore.access();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let refreshing = false;
let pending = [];

const settlePending = (error, token = null) => {
  pending.forEach(({ resolve, reject }) => error ? reject(error) : resolve(token));
  pending = [];
};

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    if (error.response?.status !== 401 || !original || original._retry ||
        original.url?.includes(API.login) || original.url?.includes(API.refresh)) {
      return Promise.reject(error);
    }

    const refresh = tokenStore.refresh();
    if (!refresh) {
      tokenStore.clear();
      window.dispatchEvent(new Event("vayu:unauthorized"));
      return Promise.reject(error);
    }

    if (refreshing) {
      return new Promise((resolve, reject) => {
        pending.push({ resolve, reject });
      }).then((token) => {
        original.headers.Authorization = `Bearer ${token}`;
        return api(original);
      });
    }

    original._retry = true;
    refreshing = true;
    try {
      const response = await axios.post(`${API_BASE_URL}${API.refresh}`, { refresh });
      const access = response.data.access;
      tokenStore.save({ access });
      settlePending(null, access);
      original.headers.Authorization = `Bearer ${access}`;
      return api(original);
    } catch (refreshError) {
      settlePending(refreshError, null);
      tokenStore.clear();
      window.dispatchEvent(new Event("vayu:unauthorized"));
      return Promise.reject(refreshError);
    } finally {
      refreshing = false;
    }
  }
);

export const endpoints = API;

export function errorMessage(error) {
  const data = error?.response?.data;
  if (!data) return error?.message || "Unexpected error. Check the API server and network.";
  if (typeof data === "string") return data;
  if (data.detail) return data.detail;
  if (data.message) return data.message;
  return Object.entries(data)
    .map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(", ") : String(value)}`)
    .join(" | ") || "Request failed.";
}

export function unwrapList(data) {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.results)) return data.results;
  if (Array.isArray(data?.data)) return data.data;
  return [];
}

export async function downloadReport(path, filename) {
  const response = await api.get(path, { responseType: "blob" });
  const url = URL.createObjectURL(response.data);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
