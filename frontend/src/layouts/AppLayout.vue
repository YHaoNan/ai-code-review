<template>
  <a-layout class="app-shell">
    <a-layout-sider width="240" class="app-sider">
      <div class="brand">
        <div class="brand-dot"></div>
        <div>
          <p class="brand-title">Code Review</p>
          <p class="brand-subtitle">Global Console</p>
        </div>
      </div>
      <a-menu mode="inline" theme="light" :selected-keys="[selectedKey]">
        <a-menu-item key="/global-config/config-management" @click="goConfig">
          配置管理
        </a-menu-item>
        <a-menu-item key="/project-management" @click="goProject">
          项目管理
        </a-menu-item>
        <a-menu-item key="/admin/overview" @click="goOverview">
          管理视图
        </a-menu-item>
      </a-menu>
    </a-layout-sider>
    <a-layout>
      <a-layout-content class="app-content">
        <RouterView />
      </a-layout-content>
    </a-layout>
  </a-layout>
</template>

<script setup>
import { computed } from "vue";
import { useRoute, useRouter, RouterView } from "vue-router";

const route = useRoute();
const router = useRouter();

const selectedKey = computed(() => route.path);
const goOverview = () => router.push("/admin/overview");
const goProject = () => router.push("/project-management");
const goConfig = () => router.push("/global-config/config-management");
</script>

<style scoped>
.app-shell {
  min-height: 100vh;
  background: #f7f8fc;
}

.app-sider {
  border-right: 1px solid #eceff5;
  background: #fff !important;
}

.brand {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 20px 16px 12px;
}

.brand-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: linear-gradient(135deg, #ff8a65, #ffd54f);
}

.brand-title {
  margin: 0;
  font-weight: 700;
}

.brand-subtitle {
  margin: 0;
  font-size: 12px;
  color: #7d8599;
}

.app-content {
  padding: 20px;
}
</style>
