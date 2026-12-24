<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElDialog } from 'element-plus/es/components/dialog/index'
import { ElMessage } from 'element-plus/es/components/message/index'
import { savePreview } from '../api'
import { useCompany } from '../stores/company'
import type { Run } from '../types'
import { date } from '../composables/runs'
const props = defineProps<{ versions: Run[]; name: string }>()
const view = useCompany()
const open = ref(false)
const saving = ref(false)
const target = computed(() => props.versions.find((v) => v.passed) || props.versions[0])
const source = computed(() => props.versions.find((v) => view.coverVersions[v.id] || (v.preview && v.passed)))
const url = computed(() =>
  source.value ? '/preview/' + source.value.id + '?v=' + (view.coverVersions[source.value.id] || 0) : '',
)
async function upload(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || saving.value) return
  const id = target.value.id
  saving.value = true
  try {
    const image = await createImageBitmap(file)
    const scale = Math.min(1, 1920 / Math.max(image.width, image.height))
    const canvas = document.createElement('canvas')
    canvas.width = Math.max(1, Math.round(image.width * scale))
    canvas.height = Math.max(1, Math.round(image.height * scale))
    const ctx = canvas.getContext('2d')
    ctx.fillStyle = '#fff'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    ctx.drawImage(image, 0, 0, canvas.width, canvas.height)
    image.close()
    await savePreview(id, canvas.toDataURL('image/jpeg', 0.9).split(',')[1])
    view.coverVersions[id] = Date.now()
    ElMessage.success('首页截图已保存')
  } finally {
    saving.value = false
  }
}
</script>
<template>
  <div class="coverCell" @click.stop>
    <button class="cover" :aria-label="name + ' 首页截图'" @click="open = true">
      <img v-if="url" :src="url" loading="lazy" alt="首页截图" />
      <span v-else>＋ 截图</span>
    </button>
    <ElDialog
      v-model="open"
      append-to-body
      destroy-on-close
      align-center
      width="min(960px,94vw)"
      :title="name + ' · 首页截图'"
    >
      <img v-if="url" class="largeCover" :src="url" :alt="name + ' 首页截图'" />
      <p v-else class="desc">暂无首页截图，可选择本地图片作为项目封面。</p>
      <template #footer>
        <div class="row">
          <small v-if="source">截图版本 {{ date(source.id) }}</small>
          <label class="primary push upload">
            {{ saving ? '保存中…' : url ? '更换截图' : '添加截图' }}
            <input type="file" accept="image/png,image/jpeg,image/webp" :disabled="saving" @change="upload" />
          </label>
        </div>
      </template>
    </ElDialog>
  </div>
</template>
<style scoped>
.cover {
  display: grid;
  place-items: center;
  width: 82px;
  aspect-ratio: 1.6;
  padding: 0;
  overflow: hidden;
  background: #f6f7ff;
  color: var(--a);
  font-size: 12px;
}
.cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: top;
  min-height: 0;
}
.largeCover {
  display: block;
  width: 100%;
  max-height: 68dvh;
  object-fit: contain;
  background: var(--bg);
}
.upload {
  position: relative;
  cursor: pointer;
  border-radius: 8px;
  padding: 8px 16px;
}
.upload input {
  position: absolute;
  inset: 0;
  opacity: 0;
  width: 100%;
  cursor: pointer;
}
@media (max-width: 760px) {
  .cover {
    width: 56px;
  }
}
</style>
