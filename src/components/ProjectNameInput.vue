<script setup lang="ts">
import { ref } from 'vue'
import { ElAutocomplete, type AutocompleteInstance } from 'element-plus/es/components/autocomplete/index'
import { useCompany } from '../stores/company'

const name = defineModel<string>({ required: true })
const view = useCompany()
const input = ref<AutocompleteInstance>()
function suggest(text: string) {
  const query = text.trim().toLowerCase()
  return view.groups.filter((value) => value.toLowerCase().includes(query)).map((value) => ({ value }))
}
// 组件在鼠标按下时会先激活输入框，需保留按下前的展开状态。
let wasOpen = false
function rememberOpenState() {
  wasOpen = !!(input.value?.activated && input.value.suggestions.length)
}
function toggleProjects() {
  if (wasOpen) {
    input.value.close()
    input.value.blur()
    return
  }
  input.value?.focus()
  input.value?.getData('')
}
</script>
<template>
  <ElAutocomplete
    ref="input"
    v-model="name"
    class="projectNameInput"
    popper-class="projectSuggestions"
    :fetch-suggestions="suggest"
    :show-arrow="false"
    :popper-options="{ modifiers: [{ name: 'offset', options: { offset: [0, 5] } }] }"
    :debounce="0"
    autocomplete="off"
  >
    <template v-if="view.groups.length" #suffix>
      <svg
        class="projectChevron"
        aria-hidden="true"
        viewBox="0 0 16 16"
        @pointerdown="rememberOpenState"
        @mousedown.stop.prevent
        @click.stop.prevent="toggleProjects"
      >
        <path
          d="M3 5.5 8 10.5 13 5.5"
          fill="none"
          stroke="currentColor"
          stroke-width="1.8"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
    </template>
  </ElAutocomplete>
</template>
