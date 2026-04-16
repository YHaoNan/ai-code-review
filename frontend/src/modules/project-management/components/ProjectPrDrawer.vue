<template>
  <a-drawer :open="open" title="项目 PR 列表" width="760" @close="emit('close')">
    <a-table
      :data-source="items"
      :loading="loading"
      :pagination="false"
      :row-key="(record: ProjectPrItem) => record.id"
      size="middle"
      class="pr-table"
    >
      <a-table-column title="标题" key="title">
        <template #default="{ record }">
          <div class="title-cell">{{ record.title }}</div>
        </template>
      </a-table-column>
      <a-table-column title="状态" data-index="status" key="status" width="120" />
      <a-table-column title="描述" key="description">
        <template #default="{ record }">
          <div class="description-cell">{{ record.description || "-" }}</div>
        </template>
      </a-table-column>
      <a-table-column title="链接" key="url" width="90">
        <template #default="{ record }">
          <a :href="record.url" target="_blank" rel="noreferrer">打开</a>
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

defineProps<{
  open: boolean;
  loading: boolean;
  items: ProjectPrItem[];
  total: number;
  page: number;
  pageSize: number;
}>();

const emit = defineEmits<{
  close: [];
  pageChange: [page: number, pageSize: number];
}>();

const onPageChange = (nextPage: number, nextPageSize: number) => {
  emit("pageChange", nextPage, nextPageSize);
};
</script>

<style scoped>
.pr-table {
  max-height: calc(100vh - 240px);
  overflow: auto;
}

.title-cell {
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.description-cell {
  max-width: 280px;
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
