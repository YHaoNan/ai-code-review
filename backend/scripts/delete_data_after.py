from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
from datetime import timedelta
from typing import Any

from code_review_platform.app import create_app
from code_review_platform.extensions import db
from code_review_platform.modules.admin_overview.models import ManagementDailySummary
from code_review_platform.modules.config_management.models import (
    IssueCategory,
    OtherConfig,
    Rule,
    RuleTag,
)
from code_review_platform.modules.project_management.models import (
    Project,
    ProjectIssueCategory,
    ProjectPR,
    ProjectRule,
    ProjectSeverityLevel,
    ProjectTagRelation,
    Tag,
)
from code_review_platform.modules.review_system.models import PullRequest, ReviewIssue, ReviewTask


# 可直接改这里，或运行时通过 --cutoff 覆盖。格式：YYYY-MM-DDTHH:MM:SS
CUTOFF_ISO = "2026-04-18T00:00:00"
# 数据库时间比真实时间慢 8 小时：db_time = real_time - 8h
DB_EARLIER_HOURS = 8


@dataclass(frozen=True)
class DeletionTarget:
    label: str
    model: Any


DELETION_ORDER: list[DeletionTarget] = [
    # 子表优先，避免关系残留。
    DeletionTarget("cr_review_issues", ReviewIssue),
    DeletionTarget("cr_review_tasks", ReviewTask),
    DeletionTarget("cr_pull_requests", PullRequest),
    DeletionTarget("pm_project_prs", ProjectPR),
    DeletionTarget("pm_project_tag_relations", ProjectTagRelation),
    DeletionTarget("pm_project_rules", ProjectRule),
    DeletionTarget("pm_project_issue_categories", ProjectIssueCategory),
    DeletionTarget("pm_project_severity_levels", ProjectSeverityLevel),
    DeletionTarget("pm_tags", Tag),
    DeletionTarget("pm_projects", Project),
    DeletionTarget("cfg_rules", Rule),
    DeletionTarget("cfg_rule_tags", RuleTag),
    DeletionTarget("cfg_issue_categories", IssueCategory),
    DeletionTarget("cfg_other_configs", OtherConfig),
    DeletionTarget("management_daily_summary", ManagementDailySummary),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Delete rows with created_at > cutoff across current data models. "
            "Default is dry-run; add --execute to perform deletion."
        )
    )
    parser.add_argument(
        "--cutoff",
        default=CUTOFF_ISO,
        help=f"Cutoff datetime in ISO format (default: {CUTOFF_ISO})",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Actually delete rows. Without this flag, script only prints counts.",
    )
    parser.add_argument(
        "--db-earlier-hours",
        type=float,
        default=DB_EARLIER_HOURS,
        help=(
            "How many hours DB time is earlier than real/system time "
            f"(default: {DB_EARLIER_HOURS})."
        ),
    )
    return parser.parse_args()


def parse_cutoff(value: str) -> datetime:
    try:
        cutoff = datetime.fromisoformat(value)
    except ValueError as exc:
        raise SystemExit(
            f"Invalid --cutoff value: {value!r}. Expected ISO format like 2026-04-18T00:00:00"
        ) from exc
    if cutoff.tzinfo is not None:
        # 当前模型中的 created_at 为 naive datetime，统一转为 naive 以便比较。
        cutoff = cutoff.replace(tzinfo=None)
    return cutoff


def main() -> None:
    args = parse_args()
    cutoff_real = parse_cutoff(args.cutoff)
    cutoff_db = cutoff_real - timedelta(hours=float(args.db_earlier_hours))

    app = create_app(
        {
            "REVIEW_TASK_POLLING_ENABLED": False,
            "DAILY_SUMMARY_JOB_ENABLED": False,
        }
    )

    with app.app_context():
        total = 0
        per_table: list[tuple[str, int]] = []

        for target in DELETION_ORDER:
            model = target.model
            count = model.query.filter(model.created_at > cutoff_db).count()
            per_table.append((target.label, count))
            total += count

        mode = "EXECUTE" if args.execute else "DRY-RUN"
        print(f"[{mode}] cutoff(real)={cutoff_real.isoformat(sep=' ')}")
        print(
            f"[{mode}] cutoff(db)={cutoff_db.isoformat(sep=' ')} "
            f"(db earlier {args.db_earlier_hours}h)"
        )
        for label, count in per_table:
            print(f" - {label}: {count}")
        print(f"Total matched rows: {total}")

        if not args.execute:
            db.session.rollback()
            print("Dry-run finished. No data deleted.")
            return

        for target in DELETION_ORDER:
            model = target.model
            model.query.filter(model.created_at > cutoff_db).delete(synchronize_session=False)

        db.session.commit()
        print("Deletion committed.")


if __name__ == "__main__":
    main()
