import { createApp } from 'vue'
import './style.css'
import App from './App.vue'
import axios from 'axios'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import router from './router'

const app = createApp(App)

// 1. 基础配置：直接请求 FastAPI 后端
axios.defaults.baseURL = 'http://localhost:8001/'
axios.defaults.headers.post['Content-Type'] = 'application/json'

// 2. 全局属性注入
app.config.globalProperties.$axios = axios

// 3. 注册插件（加上 app.use(ElementPlus)）
app.use(ElementPlus)
app.use(router)

app.mount('#app')