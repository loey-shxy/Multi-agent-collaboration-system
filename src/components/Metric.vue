<script setup lang="ts">
import Icon from './Icon.vue'
import TimeValue from './TimeValue.vue'

defineProps<{ icon: string; label: string; value: string | number; color: string; timer?: boolean }>()
</script>
<template>
  <div class="metric" :style="{ '--tone': color }">
    <span :style="{ color }"><Icon :name="icon" /></span>
    <small>{{ label }}</small>
    <strong :style="{ color }">
      <TimeValue v-if="timer" :value="value" />
      <template v-else>{{ value }}</template>
    </strong>
  </div>
</template>
