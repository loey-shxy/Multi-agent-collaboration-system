<script setup lang="ts">
import { elapsed } from '../composables/runs'
import { useCompany } from '../stores/company'

const view = useCompany()
defineProps<{ value: string | number }>()
</script>
<template>
  <span>{{ typeof value === 'number' ? elapsed(view.now - value) : value }}</span>
</template>
