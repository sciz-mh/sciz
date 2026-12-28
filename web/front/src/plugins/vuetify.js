import 'vuetify/styles'
import { createVuetify } from 'vuetify'
import { aliases, mdi } from 'vuetify/iconsets/mdi-svg'
import { fr } from 'vuetify/locale'

// Palette tirée du logo (chauve-souris lie-de-vin sur gris rosé)
const light = {
  dark: false,
  colors: {
    background: '#f6f2ef',
    surface: '#ffffff',
    'surface-bright': '#ffffff',
    'surface-light': '#efe9e5',
    'surface-variant': '#3d3540',
    'on-surface-variant': '#f5eff2',
    primary: '#8c2f39',
    'primary-darken-1': '#6e222b',
    secondary: '#5b4e77',
    error: '#b3261e',
    info: '#1e6091',
    success: '#2e7d32',
    warning: '#a85d00',
    'ev-combat': '#c0392b',
    'ev-cdm': '#a0522d',
    'ev-aa': '#7e57c2',
    'ev-tresor': '#a87b00',
    'ev-champi': '#2e7d32',
    'ev-tp': '#1e6fb8',
    'ev-cp': '#c95000',
    'ev-suivant': '#00897b',
    'ev-move': '#5d6fa8',
    'ev-user': '#607d8b',
  },
  variables: {
    'border-color': '#3d2f33',
    'border-opacity': 0.12,
  },
}

const dark = {
  dark: true,
  colors: {
    background: '#16131a',
    surface: '#211d26',
    'surface-bright': '#2c2732',
    'surface-light': '#2a2530',
    'surface-variant': '#e8e0ea',
    'on-surface-variant': '#211d26',
    primary: '#f0a6a0',
    'primary-darken-1': '#d98c86',
    secondary: '#c7b8e8',
    error: '#ff8a80',
    info: '#8ac5f0',
    success: '#81c784',
    warning: '#ffb74d',
    'ev-combat': '#ff8a80',
    'ev-cdm': '#e0a274',
    'ev-aa': '#b39ddb',
    'ev-tresor': '#e6c34a',
    'ev-champi': '#81c784',
    'ev-tp': '#82b1ff',
    'ev-cp': '#ffab70',
    'ev-suivant': '#4db6ac',
    'ev-move': '#9fa8da',
    'ev-user': '#b0bec5',
  },
  variables: {
    'border-color': '#ffffff',
    'border-opacity': 0.12,
  },
}

// Couleurs de MountyHall (paquet « parchemin ») : liens rouge sang, parchemin, toile ; textures dans styles/mh.css
const mh = {
  dark: false,
  colors: {
    background: '#bbaa9a',
    surface: '#e9e2cf',
    'surface-bright': '#f3eddc',
    'surface-light': '#d1cbb3',
    'surface-variant': '#3a302a',
    'on-surface-variant': '#ffffcc',
    'on-background': '#221a15',
    'on-surface': '#221a15',
    primary: '#8a0000',
    'primary-darken-1': '#550000',
    secondary: '#5a5a2b',
    error: '#a3140c',
    info: '#17507a',
    success: '#1f6324',
    warning: '#854600',
    'ev-combat': '#a32a1e',
    'ev-cdm': '#854221',
    'ev-aa': '#62429e',
    'ev-tresor': '#755500',
    'ev-champi': '#1f6324',
    'ev-tp': '#17578f',
    'ev-cp': '#9a3e00',
    'ev-suivant': '#00665b',
    'ev-move': '#46558a',
    'ev-user': '#455a64',
  },
  variables: {
    'border-color': '#33261c',
    'border-opacity': 0.45,
    'medium-emphasis-opacity': 0.8,
  },
}

export default createVuetify({
  locale: { locale: 'fr', messages: { fr } },
  icons: { defaultSet: 'mdi', aliases, sets: { mdi } },
  theme: {
    defaultTheme: 'system',
    themes: { light, dark, mh },
  },
  defaults: {
    VCard: { rounded: 'lg' },
    VBtn: { rounded: 'lg', style: 'text-transform: none; letter-spacing: normal;' },
    VTextField: { variant: 'outlined', density: 'comfortable', color: 'primary' },
    VTextarea: { variant: 'outlined', density: 'comfortable', color: 'primary' },
    VSelect: { variant: 'outlined', density: 'comfortable', color: 'primary' },
    VAutocomplete: { variant: 'outlined', density: 'comfortable', color: 'primary' },
    VCombobox: { variant: 'outlined', density: 'comfortable', color: 'primary' },
    VSwitch: { color: 'primary', inset: true, density: 'comfortable', hideDetails: 'auto' },
    VSlider: { color: 'primary' },
    VChip: { rounded: 'lg' },
    VTooltip: { location: 'top' },
  },
})
