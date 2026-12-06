import { createApp } from 'vue'

import App from './App.vue'
import router from './router'
import './styles/main.css'

// Element Plus 改成按需引入（见 vite.config.ts），这里不再 app.use(ElementPlus)
const app = createApp(App)
app.use(router)
app.mount('#app')
