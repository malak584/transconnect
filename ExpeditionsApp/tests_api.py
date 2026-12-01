import secrets

from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from config.tests_views import DonneesMixin, creer_entreprise
from EntrepriseApp.models import Utilisateur
from ExpeditionsApp.models import Expedition


class ApiBase(DonneesMixin, APITestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.autre_chargeur = creer_entreprise('chargeur', 4)
        # le role par defaut du modele est 'chargeur' : on fixe celui du transporteur
        Utilisateur.objects.filter(pk=cls.transporteur.gerant_id).update(role='transporteur')
        cls.transporteur.gerant.refresh_from_db()
        cls.admin = Utilisateur.objects.create_user('adm', 'adm@gmail.com', None, telephone='12345678', role='administrateur')

    def client_de(self, utilisateur):
        client = APIClient()
        client.force_authenticate(utilisateur)
        return client

    def corps(self, **kwargs):
        valeurs = {'ville_depart': 'Sousse', 'ville_arrivee': 'Gabes', 'date_souhaitee': '2026-12-15',
                   'description': 'Meubles', 'poids_kg': '800.00'}
        valeurs.update(kwargs)
        return valeurs

    @property
    def detail(self):
        return f'/api/expeditions/{self.expedition.pk}/'


class AuthentificationEtPermissionsTest(ApiBase):
    def test_visiteur_anonyme_recoit_401_partout(self):
        c = APIClient()
        self.assertEqual(c.get('/api/expeditions/').status_code, 401)
        self.assertEqual(c.get(self.detail).status_code, 401)
        self.assertEqual(c.post('/api/expeditions/', self.corps(entreprise=self.chargeur.pk), format='json').status_code, 401)
        self.assertEqual(c.patch(self.detail, {'ville_depart': 'X'}, format='json').status_code, 401)
        self.assertEqual(c.delete(self.detail).status_code, 401)
        self.assertTrue(Expedition.objects.filter(pk=self.expedition.pk).exists())

    def test_utilisateur_connecte_peut_lire(self):
        for utilisateur in (self.chargeur.gerant, self.transporteur.gerant):
            c = self.client_de(utilisateur)
            self.assertEqual(c.get('/api/expeditions/').status_code, 200)
            self.assertEqual(c.get(self.detail).status_code, 200)

    def test_authentification_par_token(self):
        token = Token.objects.create(user=self.chargeur.gerant)
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.assertEqual(c.get('/api/expeditions/').status_code, 200)
        c.credentials(HTTP_AUTHORIZATION='Token faux')
        self.assertEqual(c.get('/api/expeditions/').status_code, 401)

    def test_endpoint_de_token(self):
        gerant = self.chargeur.gerant
        mot_de_passe = secrets.token_urlsafe(16)
        gerant.set_password(mot_de_passe)
        gerant.save()
        c = APIClient()
        reponse = c.post('/api/auth/token/', {'username': gerant.username, 'password': mot_de_passe}, format='json')
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data['token'], Token.objects.get(user=gerant).key)
        self.assertEqual(c.post('/api/auth/token/', {'username': gerant.username, 'password': 'faux'}, format='json').status_code, 400)

    def test_seul_un_chargeur_peut_creer(self):
        reponse = self.client_de(self.chargeur.gerant).post('/api/expeditions/', self.corps(entreprise=self.chargeur.pk), format='json')
        self.assertEqual(reponse.status_code, 201)
        reponse = self.client_de(self.transporteur.gerant).post('/api/expeditions/', self.corps(entreprise=self.chargeur.pk), format='json')
        self.assertEqual(reponse.status_code, 403)
        self.assertEqual(Expedition.objects.filter(ville_depart='Sousse').count(), 1)

    def test_modification_reservee_au_proprietaire(self):
        for utilisateur in (self.autre_chargeur.gerant, self.transporteur.gerant):
            c = self.client_de(utilisateur)
            self.assertEqual(c.patch(self.detail, {'ville_depart': 'Pirate'}, format='json').status_code, 403)
            self.assertEqual(c.put(self.detail, self.corps(entreprise=self.chargeur.pk), format='json').status_code, 403)
        self.expedition.refresh_from_db()
        self.assertEqual(self.expedition.ville_depart, 'Tunis')
        reponse = self.client_de(self.chargeur.gerant).patch(self.detail, {'ville_depart': 'Bizerte'}, format='json')
        self.assertEqual(reponse.status_code, 200)
        self.expedition.refresh_from_db()
        self.assertEqual(self.expedition.ville_depart, 'Bizerte')

    def test_suppression_reservee_au_proprietaire(self):
        for utilisateur in (self.autre_chargeur.gerant, self.transporteur.gerant):
            self.assertEqual(self.client_de(utilisateur).delete(self.detail).status_code, 403)
        self.assertTrue(Expedition.objects.filter(pk=self.expedition.pk).exists())
        self.assertEqual(self.client_de(self.chargeur.gerant).delete(self.detail).status_code, 204)
        self.assertFalse(Expedition.objects.filter(pk=self.expedition.pk).exists())

    def test_administrateur_modifie_et_supprime_tout(self):
        c = self.client_de(self.admin)
        self.assertEqual(c.patch(self.detail, {'ville_depart': 'Admin'}, format='json').status_code, 200)
        self.assertEqual(c.delete(self.detail).status_code, 204)


class EntrepriseDeduiteDeLUtilisateurTest(ApiBase):
    def test_entreprise_du_corps_est_ignoree(self):
        # chargeur "autre" poste avec l'id de l'entreprise de l'autre chargeur : l'expedition reste a lui
        c = self.client_de(self.autre_chargeur.gerant)
        reponse = c.post('/api/expeditions/', self.corps(entreprise=self.chargeur.pk), format='json')
        self.assertEqual(reponse.status_code, 201)
        self.assertEqual(reponse.data['entreprise'], self.autre_chargeur.pk)
        self.assertEqual(Expedition.objects.get(pk=reponse.data['id']).entreprise, self.autre_chargeur)

    def test_entreprise_absente_du_corps_nest_plus_requise(self):
        reponse = self.client_de(self.chargeur.gerant).post('/api/expeditions/', self.corps(), format='json')
        self.assertEqual(reponse.status_code, 201)
        self.assertEqual(reponse.data['entreprise'], self.chargeur.pk)

    def test_entreprise_non_modifiable_par_patch_ou_put(self):
        c = self.client_de(self.chargeur.gerant)
        c.patch(self.detail, {'entreprise': self.autre_chargeur.pk}, format='json')
        c.put(self.detail, self.corps(entreprise=self.autre_chargeur.pk), format='json')
        self.expedition.refresh_from_db()
        self.assertEqual(self.expedition.entreprise, self.chargeur)

    def test_reference_non_modifiable(self):
        reponse = self.client_de(self.chargeur.gerant).post('/api/expeditions/', self.corps(reference='EXP-99-99999'), format='json')
        self.assertEqual(reponse.status_code, 201)
        self.assertNotEqual(reponse.data['reference'], 'EXP-99-99999')

    def test_utilisateur_sans_entreprise_recoit_403_et_pas_500(self):
        sans_entreprise = Utilisateur.objects.create_user('sansste', 'sansste@gmail.com', None, telephone='12345678')
        self.assertEqual(sans_entreprise.role, 'chargeur')
        reponse = self.client_de(sans_entreprise).post('/api/expeditions/', self.corps(), format='json')
        self.assertEqual(reponse.status_code, 403)

    def test_role_chargeur_avec_entreprise_transporteur_recoit_400_et_pas_500(self):
        # incoherence possible via l'admin : role chargeur mais entreprise de type transporteur
        Utilisateur.objects.filter(pk=self.transporteur.gerant_id).update(role='chargeur')
        self.transporteur.gerant.refresh_from_db()
        reponse = self.client_de(self.transporteur.gerant).post('/api/expeditions/', self.corps(), format='json')
        self.assertEqual(reponse.status_code, 400)
        self.assertFalse(Expedition.objects.filter(ville_depart='Sousse').exists())


class JwtTest(ApiBase):
    MOT_DE_PASSE = secrets.token_urlsafe(16)  # genere a chaque execution

    def setUp(self):
        gerant = self.chargeur.gerant
        gerant.set_password(self.MOT_DE_PASSE)
        gerant.save()

    def paire(self):
        reponse = APIClient().post('/api/auth/jwt/', {'username': self.chargeur.gerant.username, 'password': self.MOT_DE_PASSE}, format='json')
        self.assertEqual(reponse.status_code, 200)
        return reponse.data

    def appel(self, jeton, schema='Bearer'):
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f'{schema} {jeton}')
        return c.get('/api/expeditions/').status_code

    def test_obtention_dune_paire_de_jetons_avec_cle_primaire_user_id(self):
        # sans USER_ID_FIELD = 'user_id' ce test leverait une AttributeError (erreur 500)
        paire = self.paire()
        self.assertEqual(set(paire), {'access', 'refresh'})

    def test_access_accepte_avec_bearer_et_refuse_avec_token(self):
        paire = self.paire()
        self.assertEqual(self.appel(paire['access']), 200)
        self.assertEqual(self.appel(paire['access'], schema='Token'), 401)

    def test_mauvais_mot_de_passe(self):
        reponse = APIClient().post('/api/auth/jwt/', {'username': self.chargeur.gerant.username, 'password': 'faux'}, format='json')
        self.assertEqual(reponse.status_code, 401)

    def test_jeton_falsifie_refuse(self):
        access = self.paire()['access']
        falsifie = access[:-1] + ('A' if access[-1] != 'A' else 'B')
        self.assertEqual(self.appel(falsifie), 401)

    def test_jeton_expire_refuse(self):
        from datetime import timedelta
        jeton = AccessToken.for_user(self.chargeur.gerant)
        jeton.set_exp(lifetime=-timedelta(seconds=1))
        self.assertEqual(self.appel(str(jeton)), 401)

    def test_renouvellement_par_refresh(self):
        paire = self.paire()
        reponse = APIClient().post('/api/auth/jwt/refresh/', {'refresh': paire['refresh']}, format='json')
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(self.appel(reponse.data['access']), 200)

    def test_un_refresh_ne_sert_pas_dacces(self):
        self.assertEqual(self.appel(self.paire()['refresh']), 401)

    def test_les_permissions_s_appliquent_aussi_avec_jwt(self):
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {self.paire()['access']}")
        reponse = c.patch(f'/api/expeditions/{self.expedition.pk}/', {'ville_depart': 'Jwt'}, format='json')
        self.assertEqual(reponse.status_code, 200)
        autre = APIClient()
        autre.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(self.autre_chargeur.gerant)}")
        self.assertEqual(autre.patch(f'/api/expeditions/{self.expedition.pk}/', {'ville_depart': 'X'}, format='json').status_code, 403)
