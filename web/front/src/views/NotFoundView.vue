<template>
  <div class="notfound">
    <v-empty-state
      :image="image('confused')"
      headline="Oups !"
      title="Cette page est introuvable"
      text="La chauve-souris s'est perdue entre deux dimensions."
    >
      <template #actions>
        <v-btn color="primary" :to="isAuthenticated() ? '/voliere' : '/'">Retour à {{ isAuthenticated() ? 'la volière' : "l'accueil" }}</v-btn>
      </template>
    </v-empty-state>
  </div>
</template>

<script setup>
import { image } from '../lib/images'
import { isAuthenticated } from '../lib/session'
</script>

<style scoped>
.notfound { min-height: 100vh; display: grid; place-items: center; padding: 24px; }
</style>
