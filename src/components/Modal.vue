<script setup lang="ts">
import { ElDialog } from 'element-plus/es/components/dialog/index'
import { useDialogs } from '../stores/dialogs'

defineProps<{ name: string; title: string }>()
defineEmits(['opened'])
const dialogs = useDialogs()
</script>
<template>
  <ElDialog
    :id="name"
    :title="title"
    class="companyDialog"
    :model-value="dialogs.active === name"
    align-center
    destroy-on-close
    :close-on-click-modal="false"
    :close-on-press-escape="!dialogs.forms.matching"
    :show-close="false"
    @update:model-value="
      (value) => {
        if (!value && dialogs.active === name) dialogs.close()
      }
    "
    @opened="$emit('opened')"
  >
    <template #header="{ titleId }">
      <h2 :id="titleId">{{ title }}</h2>
      <button
        type="button"
        class="dialogClose"
        aria-label="关闭弹窗"
        title="关闭 (Esc)"
        :disabled="dialogs.forms.matching"
        @click="dialogs.close"
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
        >
          <path d="M5 5l14 14M19 5 5 19" />
        </svg>
      </button>
    </template>
    <slot />
  </ElDialog>
</template>
