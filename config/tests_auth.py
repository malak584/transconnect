import secrets

from django.test import TestCase, override_settings
from django.urls import reverse

from EntrepriseApp.models import Entreprise, Utilisateur
from ExpeditionsApp.models import Expedition
from OffresApp.models import Offre
from VehiculesApp.models import Vehicule

from .tests_views import DonneesMixin, creer_entreprise

# hachage rapide : seuls les tests qui saisissent un vrai mot de passe en ont besoin
HASH_RAPIDE = override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])

# mot de passe genere a chaque execution : aucun secret en dur dans le depot
MOT_DE_PASSE = secrets.token_urlsafe(16)


class ConnexionDeconnexionTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.utilisateur = Utilisateur.objects.create_user('alice', 'alice@gmail.com', None, telephone='12345678')

    def test_page_de_connexion_affichee(self):
        reponse = self.client.get(reverse('login'))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'csrfmiddlewaretoken')
        self.assertContains(reponse, reverse('inscription'))

    @HASH_RAPIDE
    def test_connexion_redirige_vers_login_redirect_url(self):
        Utilisateur.objects.create_user('bob', 'bob@gmail.com', MOT_DE_PASSE, telephone='12345678')
        reponse = self.client.post(reverse('login'), {'username': 'bob', 'password': MOT_DE_PASSE})
        self.assertRedirects(reponse, reverse('expeditions:liste'))

    @HASH_RAPIDE
    def test_connexion_revient_sur_la_page_demandee(self):
        Utilisateur.objects.create_user('bob', 'bob@gmail.com', MOT_DE_PASSE, telephone='12345678')
        suivant = reverse('vehicules:ajouter')
        reponse = self.client.post(reverse('login'), {'username': 'bob', 'password': MOT_DE_PASSE, 'next': suivant})
        self.assertRedirects(reponse, suivant, fetch_redirect_response=False)

    def test_mauvais_mot_de_passe(self):
        reponse = self.client.post(reverse('login'), {'username': 'alice', 'password': 'faux'})
        self.assertEqual(reponse.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_deconnexion_en_post(self):
        self.client.force_login(self.utilisateur)
        reponse = self.client.post(reverse('logout'))
        self.assertRedirects(reponse, reverse('expeditions:liste'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_deconnexion_en_get_refusee(self):
        self.client.force_login(self.utilisateur)
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)

    def test_barre_de_navigation_visiteur(self):
        reponse = self.client.get(reverse('expeditions:liste'))
        self.assertContains(reponse, reverse('login'))
        self.assertContains(reponse, reverse('inscription'))
        self.assertNotContains(reponse, f'action="{reverse("logout")}"')

    def test_barre_de_navigation_connecte(self):
        self.client.force_login(self.utilisateur)
        reponse = self.client.get(reverse('expeditions:liste'))
        self.assertContains(reponse, 'Connecté : alice')
        self.assertContains(reponse, f'action="{reverse("logout")}"')
        self.assertNotContains(reponse, f'href="{reverse("inscription")}"')


@HASH_RAPIDE
class InscriptionTest(TestCase):
    def donnees(self, **kwargs):
        valeurs = {'username': 'nouveau', 'email': 'nouveau@gmail.com', 'telephone': '12345678',
                   'password1': MOT_DE_PASSE, 'password2': MOT_DE_PASSE}
        valeurs.update(kwargs)
        return valeurs

    def test_inscription_cree_le_compte_et_connecte(self):
        reponse = self.client.post(reverse('inscription'), self.donnees())
        self.assertRedirects(reponse, reverse('entreprises:ajouter'))
        utilisateur = Utilisateur.objects.get(username='nouveau')
        self.assertEqual(self.client.session['_auth_user_id'], utilisateur.pk)
        self.assertRegex(utilisateur.user_id, r'^\d{2}user\d{2}$')
        self.assertTrue(utilisateur.check_password(MOT_DE_PASSE))

    def test_le_formulaire_nexpose_pas_les_droits(self):
        reponse = self.client.get(reverse('inscription'))
        self.assertEqual(set(reponse.context['form'].fields), {'username', 'email', 'telephone', 'password1', 'password2'})

    def test_role_et_droits_envoyes_par_le_client_sont_ignores(self):
        self.client.post(reverse('inscription'), self.donnees(role='administrateur', is_staff='on', is_superuser='on'))
        utilisateur = Utilisateur.objects.get(username='nouveau')
        self.assertNotEqual(utilisateur.role, 'administrateur')
        self.assertFalse(utilisateur.is_staff)
        self.assertFalse(utilisateur.is_superuser)

    def test_email_hors_gmail_refuse(self):
        reponse = self.client.post(reverse('inscription'), self.donnees(email='nouveau@yahoo.fr'))
        self.assertEqual(reponse.status_code, 200)
        self.assertIn('email', reponse.context['form'].errors)
        self.assertFalse(Utilisateur.objects.filter(username='nouveau').exists())

    def test_mots_de_passe_differents_refuses(self):
        reponse = self.client.post(reverse('inscription'), self.donnees(password2='autre-chose-123'))
        self.assertEqual(reponse.status_code, 200)
        self.assertIn('password2', reponse.context['form'].errors)
        self.assertFalse(Utilisateur.objects.filter(username='nouveau').exists())


@HASH_RAPIDE
class CreationEntrepriseTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.utilisateur = Utilisateur.objects.create_user('carole', 'carole@gmail.com', None, telephone='12345678')

    def donnees(self, **kwargs):
        valeurs = {'raison_sociale': 'Ste Carole', 'matricule_fiscal': '1234567AAM000', 'type_entreprise': 'transporteur',
                   'adresse': '12 rue de la Liberté, Tunis'}
        valeurs.update(kwargs)
        return valeurs

    def test_visiteur_redirige_vers_la_connexion(self):
        url = reverse('entreprises:ajouter')
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_creation_associe_lentreprise_a_lutilisateur(self):
        self.client.force_login(self.utilisateur)
        reponse = self.client.post(reverse('entreprises:ajouter'), self.donnees())
        entreprise = Entreprise.objects.get(raison_sociale='Ste Carole')
        self.assertRedirects(reponse, reverse('entreprises:detail', args=[entreprise.pk]))
        self.assertEqual(entreprise.gerant, self.utilisateur)
        self.utilisateur.refresh_from_db()
        self.assertEqual(self.utilisateur.entreprise, entreprise)
        self.assertEqual(self.utilisateur.role, 'transporteur')

    def test_le_gerant_ne_vient_pas_du_client(self):
        autre = Utilisateur.objects.create_user('autre', 'autre@gmail.com', None, telephone='12345678')
        self.client.force_login(self.utilisateur)
        reponse = self.client.get(reverse('entreprises:ajouter'))
        self.assertNotIn('gerant', reponse.context['form'].fields)
        self.client.post(reverse('entreprises:ajouter'), self.donnees(gerant=autre.pk))
        self.assertEqual(Entreprise.objects.get(raison_sociale='Ste Carole').gerant, self.utilisateur)

    def test_une_seule_entreprise_par_utilisateur(self):
        self.client.force_login(self.utilisateur)
        self.client.post(reverse('entreprises:ajouter'), self.donnees())
        reponse = self.client.post(reverse('entreprises:ajouter'), self.donnees(raison_sociale='Deuxieme', matricule_fiscal='7654321AAM000'))
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(Entreprise.objects.filter(gerant=self.utilisateur).count(), 1)

    def test_role_administrateur_conserve(self):
        Utilisateur.objects.filter(pk=self.utilisateur.pk).update(role='administrateur')
        self.client.force_login(Utilisateur.objects.get(pk=self.utilisateur.pk))
        self.client.post(reverse('entreprises:ajouter'), self.donnees())
        self.utilisateur.refresh_from_db()
        self.assertEqual(self.utilisateur.role, 'administrateur')


class VuesProtegeesTest(DonneesMixin, TestCase):
    """Un visiteur anonyme est redirige vers la connexion et rien n'est modifie."""

    def cibles(self):
        return [
            reverse('expeditions:ajouter'),
            reverse('expeditions:modifier', args=[self.expedition.reference]),
            reverse('expeditions:supprimer', args=[self.expedition.reference]),
            reverse('vehicules:ajouter'),
            reverse('vehicules:mes_vehicules'),
            reverse('vehicules:modifier', args=[self.vehicule.pk]),
            reverse('vehicules:supprimer', args=[self.vehicule.pk]),
            reverse('offres:ajouter'),
            reverse('offres:modifier', args=[self.offre.pk]),
            reverse('offres:supprimer', args=[self.offre.pk]),
            reverse('entreprises:ajouter'),
        ]

    def test_get_anonyme_redirige_vers_la_connexion_avec_next(self):
        for url in self.cibles():
            reponse = self.client.get(url)
            self.assertRedirects(reponse, f"{reverse('login')}?next={url}", msg_prefix=url)

    def test_post_anonyme_ne_modifie_rien(self):
        for url in self.cibles():
            reponse = self.client.post(url, {'prix': '1', 'delai_jours': 1})
            self.assertEqual(reponse.status_code, 302, url)
            self.assertIn(reverse('login'), reponse['Location'], url)
        self.assertTrue(Expedition.objects.filter(pk=self.expedition.pk).exists())
        self.assertTrue(Vehicule.objects.filter(pk=self.vehicule.pk).exists())
        self.assertTrue(Offre.objects.filter(pk=self.offre.pk).exists())

    def test_les_pages_de_lecture_restent_publiques(self):
        for url in (reverse('expeditions:liste'), reverse('expeditions:detail', args=[self.expedition.reference]),
                    reverse('vehicules:liste'), reverse('offres:liste'), reverse('entreprises:liste')):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_utilisateur_sans_entreprise_recoit_403(self):
        sans_entreprise = Utilisateur.objects.create_user('sansste', 'sansste@gmail.com', None, telephone='12345678')
        self.client.force_login(sans_entreprise)
        for url in (reverse('expeditions:ajouter'), reverse('vehicules:ajouter'), reverse('offres:ajouter')):
            reponse = self.client.get(url)
            self.assertEqual(reponse.status_code, 403, url)
            self.assertContains(reponse, reverse('entreprises:ajouter'), status_code=403)

    def test_type_dentreprise_incorrect_recoit_403(self):
        self.client.force_login(self.chargeur.gerant)
        for url in (reverse('vehicules:ajouter'), reverse('vehicules:mes_vehicules'), reverse('offres:ajouter'),
                    reverse('vehicules:modifier', args=[self.vehicule.pk]), reverse('offres:modifier', args=[self.offre.pk])):
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.client.force_login(self.transporteur.gerant)
        for url in (reverse('expeditions:ajouter'), reverse('expeditions:modifier', args=[self.expedition.reference]),
                    reverse('expeditions:supprimer', args=[self.expedition.reference])):
            self.assertEqual(self.client.get(url).status_code, 403, url)


class AppartenanceTest(DonneesMixin, TestCase):
    """Connecte ne veut pas dire autorise : l'objet d'une autre entreprise est introuvable (404)."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.autre_transporteur = creer_entreprise('transporteur', 3)
        cls.autre_chargeur = creer_entreprise('chargeur', 4)

    def test_un_transporteur_ne_modifie_pas_le_vehicule_dun_autre(self):
        self.client.force_login(self.autre_transporteur.gerant)
        url = reverse('vehicules:modifier', args=[self.vehicule.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        reponse = self.client.post(url, {'immatriculation': '111TUN1', 'type_vehicule': 'camion_porteur', 'capacite_kg': 1})
        self.assertEqual(reponse.status_code, 404)
        self.vehicule.refresh_from_db()
        self.assertEqual(self.vehicule.capacite_kg, 10000)

    def test_un_transporteur_ne_supprime_pas_le_vehicule_dun_autre(self):
        self.client.force_login(self.autre_transporteur.gerant)
        url = reverse('vehicules:supprimer', args=[self.vehicule.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(Vehicule.objects.filter(pk=self.vehicule.pk).exists())

    def test_le_proprietaire_garde_la_main_sur_son_vehicule(self):
        self.client.force_login(self.transporteur.gerant)
        reponse = self.client.post(reverse('vehicules:modifier', args=[self.vehicule.pk]),
                                   {'immatriculation': '111TUN1', 'type_vehicule': 'camion_porteur', 'capacite_kg': 9000})
        self.assertRedirects(reponse, reverse('vehicules:liste'))
        self.vehicule.refresh_from_db()
        self.assertEqual(self.vehicule.capacite_kg, 9000)

    def test_un_chargeur_ne_touche_pas_a_lexpedition_dun_autre(self):
        self.client.force_login(self.autre_chargeur.gerant)
        for nom in ('expeditions:modifier', 'expeditions:supprimer'):
            url = reverse(nom, args=[self.expedition.reference])
            self.assertEqual(self.client.get(url).status_code, 404, nom)
            self.assertEqual(self.client.post(url, {'ville_depart': 'Pirate'}).status_code, 404, nom)
        self.expedition.refresh_from_db()
        self.assertEqual(self.expedition.ville_depart, 'Tunis')

    def test_le_chargeur_proprietaire_modifie_et_supprime(self):
        self.client.force_login(self.chargeur.gerant)
        reponse = self.client.post(reverse('expeditions:supprimer', args=[self.expedition.reference]))
        self.assertRedirects(reponse, reverse('expeditions:liste'))
        self.assertFalse(Expedition.objects.filter(pk=self.expedition.pk).exists())

    def test_un_transporteur_ne_touche_pas_a_loffre_dun_autre(self):
        self.client.force_login(self.autre_transporteur.gerant)
        for nom in ('offres:modifier', 'offres:supprimer'):
            url = reverse(nom, args=[self.offre.pk])
            self.assertEqual(self.client.get(url).status_code, 404, nom)
            self.assertEqual(self.client.post(url, {'prix': '1', 'delai_jours': 1}).status_code, 404, nom)
        self.offre.refresh_from_db()
        self.assertEqual(self.offre.prix, 800)

    def test_mes_vehicules_ne_liste_que_les_miens(self):
        Vehicule.objects.create(immatriculation='888TUN8', type_vehicule='fourgon', capacite_kg=3000, entreprise=self.autre_transporteur)
        self.client.force_login(self.transporteur.gerant)
        reponse = self.client.get(reverse('vehicules:mes_vehicules'))
        self.assertContains(reponse, '111TUN1')
        self.assertNotContains(reponse, '888TUN8')


class AffichageSelonLeProfilTest(DonneesMixin, TestCase):
    def test_boutons_caches_au_visiteur(self):
        pages = {
            reverse('expeditions:detail', args=[self.expedition.reference]): ('modifier', 'supprimer'),
            reverse('vehicules:detail', args=[self.vehicule.pk]): ('modifier', 'supprimer'),
            reverse('offres:detail', args=[self.offre.pk]): ('modifier', 'supprimer'),
        }
        for url in pages:
            reponse = self.client.get(url)
            self.assertNotContains(reponse, 'Modifier')
            self.assertNotContains(reponse, 'Supprimer')
            self.assertNotContains(reponse, 'Proposer une offre')

    def test_boutons_visibles_pour_le_proprietaire_seulement(self):
        self.client.force_login(self.transporteur.gerant)
        self.assertContains(self.client.get(reverse('vehicules:detail', args=[self.vehicule.pk])), reverse('vehicules:modifier', args=[self.vehicule.pk]))
        self.assertContains(self.client.get(reverse('offres:detail', args=[self.offre.pk])), reverse('offres:supprimer', args=[self.offre.pk]))
        self.assertNotContains(self.client.get(reverse('expeditions:detail', args=[self.expedition.reference])),
                               reverse('expeditions:supprimer', args=[self.expedition.reference]))
        self.client.force_login(self.chargeur.gerant)
        self.assertContains(self.client.get(reverse('expeditions:detail', args=[self.expedition.reference])),
                            reverse('expeditions:supprimer', args=[self.expedition.reference]))
        self.assertNotContains(self.client.get(reverse('vehicules:detail', args=[self.vehicule.pk])), reverse('vehicules:modifier', args=[self.vehicule.pk]))

    def test_proposer_une_offre_visible_pour_un_transporteur(self):
        self.client.force_login(self.transporteur.gerant)
        reponse = self.client.get(reverse('expeditions:detail', args=[self.expedition.reference]))
        self.assertContains(reponse, 'Proposer une offre')
        self.assertContains(reponse, f'href="{reverse("offres:ajouter")}"')

    def test_navigation_selon_le_type_dentreprise(self):
        self.client.force_login(self.transporteur.gerant)
        reponse = self.client.get(reverse('expeditions:liste'))
        self.assertContains(reponse, 'Mes véhicules')
        self.assertNotContains(reponse, 'Publier une expédition')
        self.client.force_login(self.chargeur.gerant)
        reponse = self.client.get(reverse('expeditions:liste'))
        self.assertContains(reponse, 'Publier une expédition')
        self.assertNotContains(reponse, 'Mes véhicules')

    def test_navigation_utilisateur_sans_entreprise(self):
        sans_entreprise = Utilisateur.objects.create_user('sansste', 'sansste@gmail.com', None, telephone='12345678')
        self.client.force_login(sans_entreprise)
        reponse = self.client.get(reverse('expeditions:liste'))
        self.assertContains(reponse, 'Créer mon entreprise')
        self.assertNotContains(reponse, 'Mes véhicules')

    def test_lien_administration_reserve_au_staff(self):
        self.assertNotContains(self.client.get(reverse('expeditions:liste')), reverse('admin:index'))
        self.client.force_login(self.chargeur.gerant)
        self.assertNotContains(self.client.get(reverse('expeditions:liste')), reverse('admin:index'))


@HASH_RAPIDE
class ChangementMotDePasseTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.utilisateur = Utilisateur.objects.create_user('denis', 'denis@gmail.com', MOT_DE_PASSE, telephone='12345678')

    def test_visiteur_redirige_vers_la_connexion(self):
        url = reverse('password_change')
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_changement_de_mot_de_passe(self):
        self.client.force_login(self.utilisateur)
        self.assertContains(self.client.get(reverse('expeditions:liste')), reverse('password_change'))
        nouveau = secrets.token_urlsafe(16)
        reponse = self.client.post(reverse('password_change'), {
            'old_password': MOT_DE_PASSE, 'new_password1': nouveau, 'new_password2': nouveau})
        self.assertRedirects(reponse, reverse('password_change_done'))
        self.utilisateur.refresh_from_db()
        self.assertTrue(self.utilisateur.check_password(nouveau))
        self.assertContains(self.client.get(reverse('password_change_done')), 'Mot de passe modifié')


@HASH_RAPIDE
class ParcoursCompletTest(DonneesMixin, TestCase):
    """inscription -> entreprise -> vehicule -> offre -> deconnexion."""

    def test_parcours_transporteur(self):
        reponse = self.client.post(reverse('inscription'), {
            'username': 'trans', 'email': 'trans@gmail.com', 'telephone': '12345678',
            'password1': MOT_DE_PASSE, 'password2': MOT_DE_PASSE})
        self.assertRedirects(reponse, reverse('entreprises:ajouter'))

        reponse = self.client.post(reverse('entreprises:ajouter'), {
            'raison_sociale': 'Trans SA', 'matricule_fiscal': '7654321BAM000', 'type_entreprise': 'transporteur',
            'adresse': '5 avenue Habib Bourguiba, Sfax'})
        entreprise = Entreprise.objects.get(raison_sociale='Trans SA')
        self.assertRedirects(reponse, reverse('entreprises:detail', args=[entreprise.pk]))

        reponse = self.client.post(reverse('vehicules:ajouter'), {
            'immatriculation': '777TUN7', 'type_vehicule': 'camion_porteur', 'capacite_kg': 12000})
        self.assertRedirects(reponse, reverse('vehicules:liste'))
        vehicule = Vehicule.objects.get(immatriculation='777TUN7')
        self.assertEqual(vehicule.entreprise, entreprise)

        reponse = self.client.post(reverse('offres:ajouter'), {
            'expedition': self.expedition.pk, 'vehicule': vehicule.pk, 'prix': '450', 'delai_jours': 2})
        self.assertRedirects(reponse, reverse('expeditions:detail', args=[self.expedition.reference]))
        offre = Offre.objects.get(vehicule=vehicule)
        self.assertEqual(offre.transporteur, entreprise)

        reponse = self.client.post(reverse('logout'))
        self.assertRedirects(reponse, reverse('expeditions:liste'))
        self.assertNotIn('_auth_user_id', self.client.session)
