<script setup lang="ts">
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import DefaultLayout from '@/layouts/DefaultLayout.vue'
</script>

<template>
  <!-- 按需引入后没有 app.use(ElementPlus) 的全局 locale，用 config-provider 兜住中文文案 -->
  <el-config-provider :locale="zhCn">
    <DefaultLayout />
  </el-config-provider>
</template>
