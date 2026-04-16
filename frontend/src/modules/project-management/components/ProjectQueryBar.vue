<template>
  <a-card class="query-card" :bordered="false">
    <a-form layout="inline">
      <a-form-item label="项目名">
        <a-input :value="name" allow-clear placeholder="模糊检索" @update:value="emit('update:name', $event)" />
      </a-form-item>
      <a-form-item label="标签 AND">
        <a-select
          style="width: 280px"
          mode="multiple"
          :value="tagIds"
          :options="tagOptions"
          placeholder="选择标签（AND）"
          @update:value="emit('update:tagIds', $event)"
        />
      </a-form-item>
      <a-form-item>
        <a-space>
          <a-button type="primary" @click="emit('search')">查询</a-button>
          <a-button @click="emit('reset')">重置</a-button>
        </a-space>
      </a-form-item>
    </a-form>
  </a-card>
</template>

<script setup lang="ts">
defineProps<{
  name: string;
  tagIds: number[];
  tagOptions: Array<{ label: string; value: number }>;
}>();

const emit = defineEmits<{
  'update:name': [value: string];
  'update:tagIds': [value: number[]];
  search: [];
  reset: [];
}>();
</script>

<style scoped>
.query-card {
  margin-bottom: 16px;
  max-width: 100%;
}
</style>
