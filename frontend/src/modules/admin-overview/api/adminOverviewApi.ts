import { createAlova } from "alova";
import fetchAdapter from "alova/fetch";

export interface OverviewMetricBucket {
  id: number;
  name: string;
  color: string;
  count: number;
}

export interface OverviewMetrics {
  view: "day" | "week" | "month" | string;
  date: string;
  rangeStartDate: string;
  rangeEndDate: string;
  totalIssues: number;
  totalIssuesToday: number;
  bySeverity: OverviewMetricBucket[];
  byCategory: OverviewMetricBucket[];
  byProject: Array<{
    projectId: number | null;
    projectName: string;
    count: number;
  }>;
  byProjectPrCount: Array<{
    projectId: number | null;
    projectName: string;
    count: number;
  }>;
  lastEventAt: string | null;
}

export interface DailySummary {
  date: string;
  summaryMarkdown: string;
  sourceIssueCount: number;
  lastGeneratedAt: string | null;
  status: "ready" | "skipped" | "failed" | string;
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

const getOverviewMetrics = (date: string, view: "day" | "week" | "month") =>
  request
    .Get<OverviewMetrics>("/admin/overview/metrics", {
      params: { date, view },
      cacheFor: 0
    })
    .send();

const getDailySummary = (date: string) =>
  request
    .Get<DailySummary>("/admin/overview/daily-summary", {
      params: { date },
      cacheFor: 0
    })
    .send();

export const adminOverviewApi = {
  getOverviewMetrics,
  getDailySummary
};
