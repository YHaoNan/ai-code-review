import { createAlova } from "alova";
import fetchAdapter from "alova/fetch";

export interface TagItem {
  id: number;
  name: string;
}

export interface RuleItem {
  id: number;
  name: string;
  summary: string;
}

export interface PromptItem {
  issueCategoryId?: number;
  severityLevelId?: number;
  name: string;
  color: string;
  prompt: string;
}

export interface ProjectListItem {
  id: number;
  name: string;
  description: string;
  repoUrl: string;
  tags: TagItem[];
  reviewedPrCount: number;
  latestReviewedPr: ProjectPrItem | null;
  updatedAt: string;
}

export interface ProjectPrItem {
  id: number;
  externalPrId: string;
  title: string;
  description: string;
  status: string;
  url: string;
  updatedAt: string;
}

export interface ProjectDetail {
  id: number;
  name: string;
  description: string;
  repoUrl: string;
  repoProvider: string;
  tags: TagItem[];
  rules: RuleItem[];
  issueCategoryPrompts: Array<PromptItem & { issueCategoryId: number }>;
  severityLevelPrompts: Array<PromptItem & { severityLevelId: number }>;
  updatedAt: string;
}

export interface NewFormInit {
  issueCategories: Array<PromptItem & { issueCategoryId: number }>;
  severityLevels: Array<PromptItem & { severityLevelId: number }>;
}

export interface ProjectFormPayload {
  name: string;
  description: string;
  repoUrl: string;
  tagNames: string[];
  ruleIds: number[];
  issueCategoryPrompts: Array<{ issueCategoryId: number; prompt: string }>;
  severityLevelPrompts: Array<{ severityLevelId: number; prompt: string }>;
}

export interface ProjectListResponse {
  page: number;
  pageSize: number;
  total: number;
  items: ProjectListItem[];
}

export interface ProjectPrResponse {
  page: number;
  pageSize: number;
  total: number;
  items: ProjectPrItem[];
}

const request = createAlova({
  baseURL: "/api",
  requestAdapter: fetchAdapter(),
  responded: {
    onSuccess: async (response) => {
      const data = await response.json();
      if (!response.ok) {
        const message =
          typeof data?.message === "string" && data.message.length > 0
            ? data.message
            : "请求失败";
        throw new Error(message);
      }
      return data;
    }
  }
});

const listRules = () => request.Get<RuleItem[]>("/config/rules").send();

const listProjects = (params: {
  page: number;
  pageSize: number;
  name?: string;
  tagIds?: string;
}) =>
  request
    .Get<ProjectListResponse>("/projects", {
      params,
      cacheFor: 0
    })
    .send();

const createProject = (payload: ProjectFormPayload) =>
  request.Post<ProjectDetail>("/projects", payload).send();

const getProjectDetail = (projectId: number) =>
  request
    .Get<ProjectDetail>(`/projects/${projectId}`, {
      cacheFor: 0
    })
    .send();

const updateProject = (projectId: number, payload: ProjectFormPayload) =>
  request.Put<ProjectDetail>(`/projects/${projectId}`, payload).send();

const deleteProject = (projectId: number) => request.Delete(`/projects/${projectId}`).send();

const listProjectPrs = (
  projectId: number,
  page: number,
  pageSize: number
) =>
  request
    .Get<ProjectPrResponse>(`/projects/${projectId}/prs`, {
      params: { page, pageSize },
      cacheFor: 0
    })
    .send();

const getNewFormInit = () =>
  request.Get<NewFormInit>("/projects/meta/new-form-init", { cacheFor: 0 }).send();

export const projectManagementApi = {
  listRules,
  listProjects,
  createProject,
  getProjectDetail,
  updateProject,
  deleteProject,
  listProjectPrs,
  getNewFormInit
};
