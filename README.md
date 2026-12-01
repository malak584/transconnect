# TransConnect

Plateforme Django de mise en relation entre chargeurs et transporteurs.

## Workshop Sécurité — Partie A

### A1. L'API `/api/expeditions/` est ouverte

Constat fait **sans être connecté**, serveur de développement lancé (`manage.py runserver`).

Création d'une expédition de test :

```bash
curl -i -X POST http://127.0.0.1:8000/api/expeditions/ \
  -H "Content-Type: application/json" \
  -d '{"ville_depart": "Sousse", "ville_arrivee": "Tunis", "poids_kg": "100.00", "date_souhaitee": "2026-12-15", "description": "Expedition de test", "entreprise": 2}'
```

Réponse : `HTTP/1.1 201 Created`, corps `{"id":6,"reference":"EXP-26-00006",...,"statut":"publiee","entreprise":2}`.

Suppression de cette expédition :

```bash
curl -i -X DELETE http://127.0.0.1:8000/api/expeditions/6/
```

Réponse : `HTTP/1.1 204 No Content`.

### Les trois failles

1. **N'importe qui peut créer une expédition sans compte** : le POST sans authentification renvoie `201 Created`.
2. **N'importe qui peut supprimer une expédition sans compte** : le DELETE sans authentification renvoie `204 No Content`.
3. **Le client choisit `entreprise`** : le champ est accepté tel quel dans le corps de la requête, donc un client peut publier au nom d'une autre entreprise (ici l'entreprise 2, sans aucun lien avec l'appelant).

### Cause

`ExpeditionViewSet` utilise `Expedition.objects.all()` sans `permission_classes`, donc la permission par défaut de DRF (`AllowAny`) s'applique, et `ExpeditionSerializer` utilise `fields = '__all__'`, ce qui expose `entreprise` et `statut` en écriture.
