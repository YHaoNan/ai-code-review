<template>
  <a-config-provider :theme="theme">
    <RouterView />
  </a-config-provider>
</template>

<script setup>
import { RouterView } from "vue-router";

const theme = {
  token: {
    colorPrimary: "#ff8a65",
    borderRadius: 12,
    colorInfo: "#3ea9f5"
  }
};
</script>
