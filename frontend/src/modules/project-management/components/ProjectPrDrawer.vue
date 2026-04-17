<template>
  <a-drawer :open="open" title="项目 PR 列表" width="920" @close="emit('close')">
    <div class="toolbar">
      <a-space>
        <a-select
          :value="filters.status"
          :options="statusOptions"
          style="width: 140px"
          @update:value="(value) => emit('filtersChange', { ...filters, status: value || '' })"
        />
        <a-input
          :value="filters.keyword"
          allow-clear
          placeholder="标题/描述模糊搜索"
          style="width: 240px"
          @update:value="(value) => emit('filtersChange', { ...filters, keyword: value || '' })"
        />
        <a-button type="primary" @click="emit('search')">查询</a-button>
        <a-button @click="emit('reset')">重置</a-button>
      </a-space>
    </div>

    <a-table
      :data-source="items"
      :loading="loading"
      :pagination="false"
      :row-key="(record: ProjectPrItem) => record.id"
      size="middle"
      class="pr-table"
    >
      <a-table-column title="标题" key="title" width="220">
        <template #default="{ record }">
          <div class="title-cell">{{ record.title }}</div>
        </template>
      </a-table-column>
      <a-table-column title="状态" key="status" width="130">
        <template #default="{ record }">
          <a-tag :color="statusMeta(record.status).color">
            <span v-if="statusMeta(record.status).loading">⏳ </span>{{ statusMeta(record.status).label }}
          </a-tag>
        </template>
      </a-table-column>
      <a-table-column title="描述" key="description">
        <template #default="{ record }">
          <div class="description-cell">{{ record.description || "-" }}</div>
        </template>
      </a-table-column>
      <a-table-column title="操作" key="actions" width="180">
        <template #default="{ record }">
          <a-space>
            <a :href="record.url" target="_blank" rel="noreferrer">打开</a>
            <a-button size="small" @click="emit('openIssues', record)">问题列表</a-button>
          </a-space>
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
import type { ProjectPrItem } from "../api/projectManagementApi";
import { REVIEW_STATUS_META, REVIEW_STATUS_OPTIONS, type ReviewStatus } from "../constants/reviewStatus";

interface PrFilters {
  status: string;
  keyword: string;
}

defineProps<{
  open: boolean;
  loading: boolean;
  items: ProjectPrItem[];
  total: number;
  page: number;
  pageSize: number;
  filters: PrFilters;
}>();

const emit = defineEmits<{
  close: [];
  pageChange: [page: number, pageSize: number];
  filtersChange: [filters: PrFilters];
  search: [];
  reset: [];
  openIssues: [record: ProjectPrItem];
}>();

const statusOptions = REVIEW_STATUS_OPTIONS;

const statusMeta = (status: string) => {
  const key = (status || "").toUpperCase() as ReviewStatus;
  return REVIEW_STATUS_META[key] || REVIEW_STATUS_META.WAITING;
};

const onPageChange = (nextPage: number, nextPageSize: number) => {
  emit("pageChange", nextPage, nextPageSize);
};
</script>

<style scoped>
.toolbar {
  margin-bottom: 12px;
}

.pr-table {
  max-height: calc(100vh - 280px);
  overflow: auto;
}

.title-cell {
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.description-cell {
  max-width: 320px;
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
