<template>
  <a-card class="list-card" :bordered="false">
    <a-table
      :data-source="items"
      :loading="loading"
      :pagination="false"
      :row-key="(record: ProjectListItem) => record.id"
      size="middle"
    >
      <a-table-column title="项目名" key="name" width="180">
        <template #default="{ record }">
          <a class="link-cell" @click.prevent="emit('detail', record.id)">{{ record.name }}</a>
        </template>
      </a-table-column>
      <a-table-column title="描述" key="description">
        <template #default="{ record }">
          <div class="desc-cell">{{ record.description || "-" }}</div>
        </template>
      </a-table-column>
      <a-table-column title="标签" key="tags" width="220">
        <template #default="{ record }">
          <a-space wrap>
            <a-tag v-for="tag in record.tags" :key="tag.id">{{ tag.name }}</a-tag>
          </a-space>
        </template>
      </a-table-column>
      <a-table-column title="已Review PR" key="reviewedPrCount" width="120">
        <template #default="{ record }">
          <a class="link-cell" @click.prevent="emit('detailPr', record.id)">{{ record.reviewedPrCount }}</a>
        </template>
      </a-table-column>
      <a-table-column title="最近 PR" key="latestReviewedPr" width="230">
        <template #default="{ record }">
          <a v-if="record.latestReviewedPr" class="link-cell" @click.prevent="emit('detailPr', record.id)">
            {{ record.latestReviewedPr.title }}
          </a>
          <span v-else>-</span>
        </template>
      </a-table-column>
      <a-table-column title="操作" key="actions" width="210">
        <template #default="{ record }">
          <a-space>
            <a-button size="small" @click="emit('detail', record.id)">详情</a-button>
            <a-button size="small" @click="emit('edit', record.id)">编辑</a-button>
            <a-popconfirm title="确认软删除该项目吗？" @confirm="emit('delete', record.id)">
              <a-button size="small" danger>删除</a-button>
            </a-popconfirm>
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
        :page-size-options="['10', '20', '50', '100']"
        @change="onPageChange"
      />
    </div>
  </a-card>
</template>

<script setup lang="ts">
import type { ProjectListItem } from "../api/projectManagementApi";

defineProps<{
  items: ProjectListItem[];
  loading: boolean;
  page: number;
  pageSize: number;
  total: number;
}>();

const emit = defineEmits<{
  detail: [projectId: number];
  detailPr: [projectId: number];
  edit: [projectId: number];
  delete: [projectId: number];
  pageChange: [page: number, pageSize: number];
}>();

const onPageChange = (nextPage: number, nextPageSize: number) => {
  emit("pageChange", nextPage, nextPageSize);
};
</script>

<style scoped>
.list-card {
  max-width: 100%;
}

.desc-cell {
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.link-cell {
  cursor: pointer;
}

.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}
</style>
