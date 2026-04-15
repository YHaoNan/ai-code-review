import axios from "axios";

const api = axios.create({
  baseURL: "/api/config"
});

export const configApi = {
  listIssueCategories: () => api.get("/issue-categories").then((r) => r.data),
  createIssueCategory: (payload) => api.post("/issue-categories", payload).then((r) => r.data),
  updateIssueCategory: (id, payload) =>
    api.put(`/issue-categories/${id}`, payload).then((r) => r.data),
  deleteIssueCategory: (id) => api.delete(`/issue-categories/${id}`),

  listSeverityLevels: () => api.get("/severity-levels").then((r) => r.data),
  createSeverityLevel: (payload) => api.post("/severity-levels", payload).then((r) => r.data),
  updateSeverityLevel: (id, payload) =>
    api.put(`/severity-levels/${id}`, payload).then((r) => r.data),
  deleteSeverityLevel: (id) => api.delete(`/severity-levels/${id}`),

  listRules: (params) => api.get("/rules", { params }).then((r) => r.data),
  createRule: (payload) => api.post("/rules", payload).then((r) => r.data),
  updateRule: (id, payload) => api.put(`/rules/${id}`, payload).then((r) => r.data),
  deleteRule: (id) => api.delete(`/rules/${id}`),

  getIgnorefiles: () => api.get("/other/ignorefiles").then((r) => r.data),
  updateIgnorefiles: (payload) => api.put("/other/ignorefiles", payload).then((r) => r.data),
  listColorDictionary: () => api.get("/dictionaries/colors").then((r) => r.data)
};
