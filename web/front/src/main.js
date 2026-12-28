import './lib/stockage'
import { createApp } from 'vue'
import '@fontsource-variable/inter'
import vuetify from './plugins/vuetify'
import './styles/main.css'
import './styles/mh.css'
import router from './router'
import App from './App.vue'
import { loadSession } from './lib/session'

loadSession()

createApp(App).use(vuetify).use(router).mount('#app')
