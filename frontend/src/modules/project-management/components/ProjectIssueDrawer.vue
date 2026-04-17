<template>
  <a-drawer :open="open" title="项目 Issue 列表" width="1080" @close="emit('close')">
    <div class="toolbar">
      <a-space wrap>
        <a-select
          :value="filters.prId"
          :options="prOptions"
          style="width: 240px"
          allow-clear
          placeholder="归属PR"
          @update:value="(value) => emit('filtersChange', { ...filters, prId: value as number | undefined })"
        />
        <a-select
          :value="filters.categoryId"
          :options="categoryOptions"
          style="width: 180px"
          allow-clear
          placeholder="问题分类"
          @update:value="(value) => emit('filtersChange', { ...filters, categoryId: value as number | undefined })"
        />
        <a-select
          :value="filters.severityId"
          :options="severityOptions"
          style="width: 180px"
          allow-clear
          placeholder="严重性等级"
          @update:value="(value) => emit('filtersChange', { ...filters, severityId: value as number | undefined })"
        />
        <a-button type="primary" @click="emit('search')">查询</a-button>
        <a-button @click="emit('reset')">重置</a-button>
      </a-space>
    </div>

    <a-table
      :data-source="items"
      :loading="loading"
      :pagination="false"
      :row-key="(record: ProjectIssueItem) => record.id"
      size="middle"
      class="issue-table"
    >
      <a-table-column title="PR" key="prTitle" width="200">
        <template #default="{ record }">
          <a :href="record.prUrl" target="_blank" rel="noreferrer">{{ record.prTitle }}</a>
        </template>
      </a-table-column>
      <a-table-column title="文件" key="filename" width="280">
        <template #default="{ record }">
          <a-tooltip :title="formatIssueFile(record)">
            <div class="ellipsis-cell">{{ formatIssueFile(record) }}</div>
          </a-tooltip>
        </template>
      </a-table-column>
      <a-table-column title="分类" key="category" width="130">
        <template #default="{ record }">
          <a-tag :color="record.categoryColor">{{ record.categoryName }}</a-tag>
        </template>
      </a-table-column>
      <a-table-column title="等级" key="severity" width="130">
        <template #default="{ record }">
          <a-tag :color="record.severityColor">{{ record.severityName }}</a-tag>
        </template>
      </a-table-column>
      <a-table-column title="描述" key="description">
        <template #default="{ record }">
          <a-tooltip :title="record.description">
            <div class="ellipsis-cell">{{ record.description }}</div>
          </a-tooltip>
        </template>
      </a-table-column>
      <a-table-column title="建议" key="suggestion">
        <template #default="{ record }">
          <a-tooltip :title="record.suggestion">
            <div class="ellipsis-cell">{{ record.suggestion }}</div>
          </a-tooltip>
        </template>
      </a-table-column>
    </a-table>

    <div class="pager">
      <a-pagination
        :current="page"
        :page-size="pageSize"
        :total="total"
        show-size-changer
        :page-size-options="['10', '20', '50']"
        @change="onPageChange"
      />
    </div>
  </a-drawer>
</template>

<script setup lang="ts">
import { computed } from "vue";
import type { ProjectIssueItem, ProjectPrItem, PromptItem } from "../api/projectManagementApi";

interface IssueFilters {
  prId?: number;
  categoryId?: number;
  severityId?: number;
}

const props = defineProps<{
  open: boolean;
  loading: boolean;
  items: ProjectIssueItem[];
  total: number;
  page: number;
  pageSize: number;
  filters: IssueFilters;
  prs: ProjectPrItem[];
  categories: Array<PromptItem & { issueCategoryId: number }>;
  severities: Array<PromptItem & { severityLevelId: number }>;
}>();

const emit = defineEmits<{
  close: [];
  pageChange: [page: number, pageSize: number];
  filtersChange: [filters: IssueFilters];
  search: [];
  reset: [];
}>();

const prOptions = computed(() =>
  props.prs.map((item) => ({
    label: `${item.externalPrId} - ${item.title}`,
    value: item.id
  }))
);
const categoryOptions = computed(() =>
  props.categories.map((item) => ({
    label: item.name,
    value: item.issueCategoryId
  }))
);
const severityOptions = computed(() =>
  props.severities.map((item) => ({
    label: item.name,
    value: item.severityLevelId
  }))
);

const onPageChange = (nextPage: number, nextPageSize: number) => {
  emit("pageChange", nextPage, nextPageSize);
};

const formatIssueFile = (record: ProjectIssueItem): string => {
  if (record.startLine == null) {
    return record.filename;
  }
  if (record.endLine == null || record.endLine === record.startLine) {
    return `${record.filename}:${record.startLine}`;
  }
  return `${record.filename}:${record.startLine}~${record.endLine}`;
};
</script>

<style scoped>
.toolbar {
  margin-bottom: 12px;
}

.issue-table {
  max-height: calc(100vh - 280px);
  overflow: auto;
}

.ellipsis-cell {
  max-width: 360px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pager {
  margin-top: 14px;
  display: flex;
  justify-content: flex-end;
}
</style>
