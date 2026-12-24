import { createApp } from 'vue'
import App from './App.vue'
import 'element-plus/es/components/button/style/css'
import 'element-plus/es/components/checkbox/style/css'
import 'element-plus/es/components/form/style/css'
import 'element-plus/es/components/input/style/css'
import 'element-plus/es/components/select/style/css'
import { createPinia } from 'pinia'
import { ElMessage } from 'element-plus/es/components/message/index'
import 'element-plus/es/components/dialog/style/css'
import 'element-plus/es/components/message/style/css'
import 'element-plus/es/components/autocomplete/style/css'
import './styles/theme.css'
import './styles/select.css'
import { router } from './router'
const app = createApp(App)
app.config.errorHandler = (err) => {
  console.error(err)
  ElMessage.error(err instanceof Error ? err.message : '操作失败')
}
app.use(createPinia()).use(router)
router.isReady().then(() => app.mount('#app'))
