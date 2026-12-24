<script setup lang="ts">
import type { Run } from '../types'
import { delivered } from '../composables/runs'

defineProps<{ run: Run }>()
</script>
<template>
  <a v-if="run.passed && delivered(run)" class="download" :href="'/download/' + run.id" download>
    ↓ 下载交付包
  </a>
</template>
