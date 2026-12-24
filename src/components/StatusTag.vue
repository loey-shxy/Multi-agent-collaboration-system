<script setup lang="ts">
import type { Run } from '../types'

defineProps<{ run: Run }>()
</script>
<template>
  <span class="pill" :class="run.live ? 'go' : run.passed ? 'ok' : 'bad'">
    <i class="dot"></i>
    {{ run.live ? '进行中' : run.passed ? '已完成' : '已中止' }}
  </span>
</template>
