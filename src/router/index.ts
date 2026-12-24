import { createRouter, createWebHashHistory } from 'vue-router'
import Home from '../views/Home.vue'
import Projects from '../views/Projects.vue'
import Roles from '../views/Roles.vue'
import Tasks from '../views/Tasks.vue'
import Settings from '../views/Settings.vue'
import Board from '../views/Board.vue'
import Notes from '../views/Notes.vue'
import Cost from '../views/Cost.vue'

export const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/home', name: 'home', component: Home },
    { path: '/roles', name: 'roles', component: Roles },
    { path: '/projects', name: 'projects', component: Projects },
    { path: '/board', name: 'board', component: Board },
    { path: '/live/:role?', name: 'live', component: Tasks },
    { path: '/history/:id?/:role?', name: 'history', component: Tasks },
    { path: '/messages', name: 'messages', component: Notes },
    { path: '/docs', name: 'docs', component: Notes },
    { path: '/cost', name: 'cost', component: Cost },
    { path: '/settings', name: 'settings', component: Settings },
    { path: '/:pathMatch(.*)*', redirect: '/home' },
  ],
})
