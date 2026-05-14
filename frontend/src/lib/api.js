import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
export const API = `${BACKEND_URL}/api`;

export const api = axios.create({
  baseURL: API,
  headers: { "Content-Type": "application/json" },
});

export const fetchJSON = async (path) => (await api.get(path)).data;
export const postJSON = async (path, body) => (await api.post(path, body)).data;
