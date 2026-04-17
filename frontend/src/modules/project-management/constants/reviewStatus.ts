export const REVIEW_STATUS = {
  WAITING: "WAITING",
  RUNNING: "RUNNING",
  SUCCESS: "SUCCESS",
  FAILED: "FAILED"
} as const;

export type ReviewStatus = (typeof REVIEW_STATUS)[keyof typeof REVIEW_STATUS];

export const REVIEW_STATUS_META: Record<
  ReviewStatus,
  { label: string; color: string; loading?: boolean }
> = {
  WAITING: { label: "排队中", color: "gold" },
  RUNNING: { label: "运行中", color: "processing", loading: true },
  SUCCESS: { label: "成功", color: "success" },
  FAILED: { label: "失败", color: "error" }
};

export const REVIEW_STATUS_OPTIONS = [
  { label: "全部状态", value: "" },
  { label: REVIEW_STATUS_META.WAITING.label, value: REVIEW_STATUS.WAITING },
  { label: REVIEW_STATUS_META.RUNNING.label, value: REVIEW_STATUS.RUNNING },
  { label: REVIEW_STATUS_META.SUCCESS.label, value: REVIEW_STATUS.SUCCESS },
  { label: REVIEW_STATUS_META.FAILED.label, value: REVIEW_STATUS.FAILED }
];
