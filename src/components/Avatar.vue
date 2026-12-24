<script setup lang="ts">
import { computed } from 'vue'
import { color } from '../composables/runs'

const props = defineProps<{ id: number }>()
const c = computed(() => color(props.id))
const mark = computed(
  () =>
    [
      'M18 16h12M18 21h12',
      'M24 13V6M21 6h6',
      'M12 18l-4-6M36 18l4-6',
      'M11 22H6v8h5M37 22h5v8h-5',
      'M17 14l-3-6M31 14l3-6',
    ][props.id % 5],
)
</script>
<template>
  <svg class="face" viewBox="0 0 48 48">
    <rect width="48" height="48" :fill="c" opacity=".14" />
    <path :d="mark" :stroke="c" stroke-width="3" stroke-linecap="round" />
    <rect x="9" y="13" width="30" height="25" rx="9" :fill="c" />
    <rect x="12" y="17" width="24" height="15" rx="6" fill="#18223c" />
    <path d="M19 23v3M29 23v3" stroke="white" stroke-linecap="round" stroke-width="3" />
    <path d="M21 35h6" stroke="white" stroke-width="1.5" />
  </svg>
</template>
