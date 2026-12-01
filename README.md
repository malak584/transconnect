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

### A5. Matrice de tests 401 / 403

Tests faits sur le serveur de développement avec un token par compte. Expéditions de test : A1 et A2 appartiennent à l'entreprise A (`chargeur_a`), B1 et B2 à l'entreprise B (`chargeur_b`).

| # | Compte | Requête | Attendu | Observé |
|---|--------|---------|---------|---------|
| 1 | Anonyme | GET liste | 401 | 401 `Authentication credentials were not provided.` |
| 2 | Token invalide | GET liste | 401 | 401 `Invalid token.` |
| 3 | chargeur_a | GET liste | 200 | 200 |
| 4 | transporteur_a | POST | 403 | 403 `Réservé aux chargeurs.` |
| 5 | chargeur_a | POST valide | 201, entreprise = A | 201, `entreprise` = A (3) |
| 6 | chargeur_a | PATCH expédition de B | 403 | 403 `Vous n'êtes pas propriétaire de cette ressource.` |
| 7 | chargeur_a | PATCH la sienne | 200 | 200 |
| 8 | chargeur_a | DELETE la sienne | 204 | 204 |
| 9 | admin_a | DELETE expédition de B | 204 | 204 |
| 10 | transporteur_a | DELETE | 403 | 403 `Vous n'êtes pas propriétaire de cette ressource.` |

### Questions

1. **401 ou 403 ?** Au cas 1, le serveur ne sait pas qui appelle : pas de token, donc 401 (« non authentifié »), avec un en-tête `WWW-Authenticate` qui indique comment s'authentifier (`Token` à l'étape A5 ; `Bearer realm="api"` depuis que `JWTAuthentication` est la première classe, en partie B). Au cas 4, le serveur sait très bien qui appelle (`transporteur_a`), mais son rôle n'a pas le droit de créer une expédition : 403 (« authentifié mais interdit »).

2. **Session en premier.** En mettant `SessionAuthentication` avant `TokenAuthentication` dans `DEFAULT_AUTHENTICATION_CLASSES`, le cas 1 renvoie **403 au lieu de 401** (le cas 2 aussi). DRF choisit le code d'après la première classe d'authentification : la session n'envoie pas d'en-tête `WWW-Authenticate`, donc DRF ne peut pas répondre 401 et renvoie 403. L'ordre d'origine a été rétabli ensuite (Token, Session, Basic à ce moment-là ; `JWTAuthentication` a été ajoutée en première position en partie B).

3. **Modifier `statut`.** Ce n'est pas acceptable aujourd'hui : `statut` est encore modifiable par PATCH, donc un chargeur pourrait marquer lui-même une expédition comme « livrée ». Il faut rendre `statut` en lecture seule et ne le changer que par une action dédiée qui vérifie qui a le droit de faire chaque transition.

## Workshop Sécurité — Partie B

### B1. JWT (SimpleJWT)

- Routes : `POST /api/auth/jwt/` (renvoie `access` et `refresh`) et `POST /api/auth/jwt/refresh/` (renvoie un nouvel `access`).
- Appel de l'API avec le mot-clé `Bearer` (`Authorization: Bearer <access>`), alors que le token DRF utilise `Token`.
- `SIMPLE_JWT` : access 15 minutes, refresh 1 jour, `USER_ID_FIELD = 'user_id'` car la clé primaire de `Utilisateur` s'appelle `user_id` et non `id`.

Résultats observés :

| Essai | Résultat |
|-------|----------|
| Obtention de la paire de jetons | 200, `access` et `refresh` |
| GET avec `Bearer <access>` | 200 |
| GET avec `Token <access>` (mauvais mot-clé) | 401 |
| Jeton modifié d'un seul caractère | 401 `Token is invalid` |
| Access expiré (durée réglée à 10 s, attente de 11 s) | 401 |
| Renouvellement avec le refresh, puis nouvel appel | 200, puis 200 |

**Contenu du jeton (B1.7).** Le payload décodé contient `token_type`, `exp`, `iat`, `jti` et `user_id`.

**Pourquoi ne jamais mettre d'information secrète dans un JWT ?** Le payload est seulement encodé en base64, pas chiffré : n'importe qui qui possède le jeton peut le décoder sans connaître la `SECRET_KEY` (la clé ne sert qu'à vérifier la signature). La signature garantit que le contenu n'a pas été modifié, pas qu'il est confidentiel. Un mot de passe ou une donnée sensible placés dans le jeton seraient donc lisibles par tous ceux qui l'interceptent ou le copient.

**Comparaison Token DRF / JWT (B1.10)** : voir le tableau de la section « Sécurité » ci-dessous.

### B2. Vehicule, Offre et Entreprise

- **Vehicule** : création réservée aux transporteurs (`IsTransporteur`), modification et suppression réservées au transporteur propriétaire ou à un admin ; `entreprise` est déduite de l'utilisateur et en lecture seule.
- **Offre** : création réservée aux transporteurs ; `transporteur` est déduit de l'utilisateur et en lecture seule ; `IsOwnerEntrepriseOrAdmin` est réutilisée sans duplication grâce à l'attribut `owner_field = 'transporteur'` défini sur la vue. Le véhicule doit appartenir à l'entreprise de l'utilisateur connecté (comparaison `vehicule.entreprise` / `request.user.entreprise` dans le serializer).
- **`get_queryset` de Offre** : un admin voit tout, un transporteur voit `transporteur = son entreprise`, un chargeur voit `expedition__entreprise = son entreprise`. Une offre hors de ce périmètre renvoie 404 (on ne confirme pas son existence).
- **`statut` de Offre est en lecture seule** : sinon un transporteur pourrait s'auto-déclarer « acceptée », ce qui déclenche la cascade du modèle sur l'expédition (et refuse les offres concurrentes). L'acceptation par le chargeur n'est pas traitée dans cet atelier.
- **Entreprise** : lecture seule (`ReadOnlyModelViewSet`) ; le gérant n'est pas exposé.
- **`GET /api/expeditions/{id}/offres/`** : réservé au chargeur propriétaire de l'expédition ou à un admin (403 pour tous les autres, y compris le transporteur auteur d'une offre).
- Les règles du modèle (`clean`) qui lèvent une `ValidationError` Django (doublon d'offre, expédition fermée, entreprise du mauvais type…) donnent une réponse 400 et non une erreur 500.

**Pourquoi un transporteur ne doit-il pas voir les offres de ses concurrents ?** Parce qu'une offre contient le prix et le délai qu'un transporteur propose : ce sont des informations commerciales confidentielles. Un concurrent qui les voit pourrait s'aligner ou faire une offre légèrement moins chère sans jamais dévoiler son propre prix, ce qui fausse la concurrence ; la confidentialité des offres protège aussi les transporteurs entre eux. Seul le chargeur qui a publié l'expédition (et l'admin) a besoin de comparer toutes les offres.

## Sécurité

### Authentification

| Mécanisme | Route / en-tête | Remarque |
|-----------|-----------------|----------|
| JWT (SimpleJWT) | `POST /api/auth/jwt/`, `POST /api/auth/jwt/refresh/` ; `Authorization: Bearer <access>` | Access 15 min, refresh 1 jour. |
| Token DRF | `POST /api/auth/token/` ; `Authorization: Token <token>` | Un token par utilisateur, sans expiration. |
| Session | `/api-auth/login/` (Browsable API) | Pour l'utilisation dans le navigateur. |
| Basic | `curl -u utilisateur:mot_de_passe` | Renvoie le mot de passe à chaque requête : à réserver au HTTPS. |

`JWTAuthentication` est la première classe de `DEFAULT_AUTHENTICATION_CLASSES` : un anonyme reçoit donc bien 401 (et non 403). Permission par défaut : `IsAuthenticated`.

### Matrice des droits finale

Rôles : `chargeur`, `transporteur`, `administrateur` (champ `role` de `Utilisateur`).

| Ressource | Lecture | Création | Modification / suppression |
|-----------|---------|----------|----------------------------|
| Expedition | Tout utilisateur authentifié | Chargeur, pour sa propre entreprise (`entreprise` déduite de l'utilisateur) | Chargeur propriétaire, ou admin |
| `GET /api/expeditions/{id}/offres/` | Chargeur propriétaire de l'expédition, ou admin | — | — |
| Offre | Transporteur : ses offres ; chargeur : les offres reçues sur ses expéditions ; admin : tout | Transporteur, pour sa propre entreprise (`transporteur` déduit), avec son véhicule | Transporteur propriétaire, ou admin |
| Vehicule | Tout utilisateur authentifié | Transporteur, pour sa propre entreprise (`entreprise` déduite) | Transporteur propriétaire, ou admin |
| Entreprise | Tout utilisateur authentifié | Non exposé (lecture seule) | Non exposé (lecture seule) |

Codes de réponse : 401 si l'utilisateur n'est pas authentifié, 403 si son rôle ou son statut de propriétaire ne l'autorise pas, 404 pour une offre hors de son périmètre.

### Comparaison Token DRF / JWT

| Critère | Token DRF | JWT (SimpleJWT) |
|---------|-----------|-----------------|
| Où est-il vérifié ? | En base de données : le serveur cherche le token dans la table `authtoken_token` à chaque requête. | Par la signature, avec la `SECRET_KEY` : le serveur n'a pas besoin de consulter la base pour valider le jeton. |
| Durée de vie | Illimitée : un seul token par utilisateur, sans expiration. | Courte : access 15 minutes, renouvelable avec un refresh (1 jour). |
| Comment le révoquer ? | En supprimant la ligne du token en base : effet immédiat. | Difficile : un access reste valide jusqu'à son expiration ; la liste noire du refresh n'est pas traitée dans cet atelier. |
| Idéal pour… | Scripts, outils internes, petits clients simples. | Applications mobiles et ERP qui appellent l'API, avec des jetons courts. |

### Comptes de test

Noms d'utilisateur uniquement (les mots de passe ne sont jamais notés dans le dépôt) : `chargeur_a`, `chargeur_b` (rôle chargeur), `transporteur_a`, `transporteur_b` (rôle transporteur), `admin_a` (rôle administrateur).

### Résultat des tests

`python manage.py test` : **157 tests, tous réussis**, dont les tests de l'API :

- Expedition : visiteur anonyme (401), permissions par rôle et par propriétaire, `entreprise` déduite de l'utilisateur, authentification par token et par JWT (paire de jetons, `Bearer`, jeton falsifié, jeton expiré, renouvellement).
- Vehicule, Offre, Entreprise : 401 / 403 / 404, création réservée aux transporteurs, véhicule d'un autre transporteur refusé, `statut` et `transporteur` non modifiables, portée de `get_queryset` selon le rôle, action `/offres/` réservée au chargeur propriétaire, Entreprise en lecture seule.

### Secrets

Aucun mot de passe, token ni `SECRET_KEY` n'est dans le dépôt : `SECRET_KEY` est lue dans `.env` (ignoré par git), la base `*.sqlite3` est ignorée, et les mots de passe des tests d'API et d'authentification sont générés à l'exécution (les anciens tests utilisent un mot de passe factice, sans valeur).
