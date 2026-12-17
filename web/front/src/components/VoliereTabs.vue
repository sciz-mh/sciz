<template>
  <v-tabs color="primary" class="mb-4">
    <v-tab to="/voliere" exact>Notifications</v-tab>
    <v-tab :to="prefs.coterieId > 0 ? '/voliere/carte/' + prefs.coterieId : '/voliere/carte'">Carte</v-tab>
  </v-tabs>
</template>

<script setup>
import { prefs } from '../lib/prefs'
</script>
