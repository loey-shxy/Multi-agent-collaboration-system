<script setup lang="ts">
import { watch, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useCompany } from './stores/company'
import Shell from './layouts/Shell.vue'

const view = useCompany()
const page = useRoute()
const router = useRouter()
const stopPolling = view.start()
onBeforeUnmount(stopPolling)
watch(
  () => [view.current, view.pending] as const,
  ([run, pending], [previous, id]) => {
    if (
      page.name === 'live' &&
      run &&
      !run.live &&
      !pending &&
      ((id === run.id && !!id) || (previous?.live && previous.id === run.id))
    )
      router.replace('/history/' + run.id)
  },
)
</script>
<template><Shell /></template>
