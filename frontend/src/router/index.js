import { createRouter, createWebHistory } from "vue-router";
import { clearAuth, hasValidSession } from "../utils/auth";

const routes = [
    // 根路径：访问 http://localhost:8081 显示 login.vue
    {
        path: '/',
        component: () => import('../components/login.vue')
    },
    {
        path: '/chat',
        meta: { Login: true },
        component: () => import('../components/chat.vue')
    },
    {
        path: '/dashboard',
        meta: { Login: true },
        component: () => import('../components/HeritageDashboard.vue')
    },
    {
        path: '/data',
        component: () => import('../components/HeritageData.vue')
    },
    {
        path: '/debug',
        component: () => import('../components/DebugConsole.vue')
    },
    {
        path: '/hello',
        component: () => import('../components/HelloWorld.vue')
    }
]

const router = createRouter({
    history: createWebHistory(),
    routes
})

//
router.beforeEach((to) => {
    if (to.meta.Login && !hasValidSession()) {
        clearAuth()                   // 缺 token、坏 token 或过期都回登录
        return '/'                    // 登录页在根路径，跳回 '/'
    }
    if (to.path === '/' && hasValidSession()) {
        return '/chat'
    }
})

export default router
