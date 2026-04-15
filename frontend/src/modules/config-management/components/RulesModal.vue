<template>
  <a-modal
    :open="open"
    :title="title"
    destroy-on-close
    width="720px"
    @ok="onSubmit"
    @cancel="$emit('cancel')"
  >
    <a-form layout="vertical">
      <a-form-item label="Rule 名称" required>
        <a-input v-model:value="localState.name" maxlength="128" />
      </a-form-item>
      <a-form-item label="Rules 简介" required>
        <a-textarea v-model:value="localState.summary" :rows="2" />
      </a-form-item>
      <a-form-item label="Rules 标签">
        <a-select
          v-model:value="localState.tags"
          mode="tags"
          :token-separators="[',']"
          placeholder="输入后回车创建标签"
        />
      </a-form-item>
      <a-form-item label="文件排除规则（每行一个正则）">
        <a-textarea v-model:value="excludePatternText" :rows="3" />
      </a-form-item>
      <a-form-item label="Rules 内容" required>
        <a-textarea
          v-model:value="localState.content"
          :rows="8"
          :maxlength="2000"
          show-count
        />
      </a-form-item>
    </a-form>
  </a-modal>
</template>

<script setup>
import { computed, reactive, watch } from "vue";

const props = defineProps({
  open: Boolean,
  title: String,
  modelValue: {
    type: Object,
    default: () => ({
      id: undefined,
      name: "",
      summary: "",
      tags: [],
      exclude_file_patterns: [],
      content: ""
    })
  }
});

const emit = defineEmits(["save", "cancel"]);
const localState = reactive({
  id: undefined,
  name: "",
  summary: "",
  tags: [],
  exclude_file_patterns: [],
  content: ""
});

watch(
  () => props.modelValue,
  (value) => Object.assign(localState, value || {}),
  { immediate: true, deep: true }
);

const excludePatternText = computed({
  get: () => (localState.exclude_file_patterns || []).join("\n"),
  set: (value) => {
    localState.exclude_file_patterns = value
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
  }
});

const onSubmit = () => emit("save", { ...localState });
</script>
