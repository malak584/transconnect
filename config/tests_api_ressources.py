from rest_framework.test import APIClient

from EntrepriseApp.models import Utilisateur
from ExpeditionsApp.models import Expedition
from ExpeditionsApp.tests_api import ApiBase
from OffresApp.models import Offre
from VehiculesApp.models import Vehicule

from .tests_views import creer_entreprise


class RessourcesBase(ApiBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.autre_transporteur = creer_entreprise('transporteur', 5)
        Utilisateur.objects.filter(pk=cls.autre_transporteur.gerant_id).update(role='transporteur')
        cls.autre_transporteur.gerant.refresh_from_db()
        cls.vehicule_autre = Vehicule.objects.create(immatriculation='999TUN9', type_vehicule='camion_porteur',
                                                     capacite_kg=10000, entreprise=cls.autre_transporteur)
        cls.exp_ouverte = cls.nouvelle_expedition()

    def corps_vehicule(self, **kwargs):
        valeurs = {'immatriculation': '555TUN5', 'type_vehicule': 'fourgon', 'capacite_kg': 2000}
        valeurs.update(kwargs)
        return valeurs

    def corps_offre(self, **kwargs):
        valeurs = {'expedition': self.exp_ouverte.pk, 'vehicule': self.vehicule.pk, 'prix': '700.00', 'delai_jours': 3}
        valeurs.update(kwargs)
        return valeurs


class VehiculeApiTest(RessourcesBase):
    def url(self, vehicule=None):
        return f'/api/vehicules/{vehicule.pk}/' if vehicule else '/api/vehicules/'

    def test_visiteur_anonyme_recoit_401(self):
        c = APIClient()
        self.assertEqual(c.get(self.url()).status_code, 401)
        self.assertEqual(c.post(self.url(), self.corps_vehicule(), format='json').status_code, 401)
        self.assertEqual(c.delete(self.url(self.vehicule)).status_code, 401)

    def test_tout_utilisateur_connecte_peut_lire(self):
        for utilisateur in (self.chargeur.gerant, self.transporteur.gerant, self.autre_transporteur.gerant):
            c = self.client_de(utilisateur)
            self.assertEqual(c.get(self.url()).status_code, 200)
            self.assertEqual(c.get(self.url(self.vehicule)).status_code, 200)

    def test_creation_reservee_aux_transporteurs(self):
        reponse = self.client_de(self.transporteur.gerant).post(self.url(), self.corps_vehicule(), format='json')
        self.assertEqual(reponse.status_code, 201)
        self.assertEqual(reponse.data['entreprise'], self.transporteur.pk)
        self.assertEqual(self.client_de(self.chargeur.gerant).post(self.url(), self.corps_vehicule(immatriculation='666TUN6'), format='json').status_code, 403)
        self.assertFalse(Vehicule.objects.filter(immatriculation='666TUN6').exists())

    def test_entreprise_du_corps_est_ignoree(self):
        reponse = self.client_de(self.transporteur.gerant).post(
            self.url(), self.corps_vehicule(entreprise=self.autre_transporteur.pk), format='json')
        self.assertEqual(reponse.status_code, 201)
        self.assertEqual(Vehicule.objects.get(immatriculation='555TUN5').entreprise, self.transporteur)

    def test_transporteur_sans_entreprise_recoit_403(self):
        sans = Utilisateur.objects.create_user('sansv', 'sansv@gmail.com', None, telephone='12345678', role='transporteur')
        self.assertEqual(self.client_de(sans).post(self.url(), self.corps_vehicule(), format='json').status_code, 403)

    def test_immatriculation_deja_utilisee_donne_400(self):
        reponse = self.client_de(self.transporteur.gerant).post(self.url(), self.corps_vehicule(immatriculation='111TUN1'), format='json')
        self.assertEqual(reponse.status_code, 400)

    def test_entreprise_de_type_chargeur_donne_400_et_pas_500(self):
        # incoherence possible via l'admin : role transporteur mais entreprise de type chargeur
        Utilisateur.objects.filter(pk=self.chargeur.gerant_id).update(role='transporteur')
        self.chargeur.gerant.refresh_from_db()
        reponse = self.client_de(self.chargeur.gerant).post(self.url(), self.corps_vehicule(), format='json')
        self.assertEqual(reponse.status_code, 400)

    def test_modification_et_suppression_reservees_au_proprietaire(self):
        for utilisateur in (self.autre_transporteur.gerant, self.chargeur.gerant):
            c = self.client_de(utilisateur)
            self.assertEqual(c.patch(self.url(self.vehicule), {'capacite_kg': 1}, format='json').status_code, 403)
            self.assertEqual(c.delete(self.url(self.vehicule)).status_code, 403)
        self.vehicule.refresh_from_db()
        self.assertEqual(self.vehicule.capacite_kg, 10000)
        c = self.client_de(self.transporteur.gerant)
        self.assertEqual(c.patch(self.url(self.vehicule), {'capacite_kg': 9000}, format='json').status_code, 200)
        self.vehicule.refresh_from_db()
        self.assertEqual(self.vehicule.capacite_kg, 9000)

    def test_entreprise_non_modifiable_par_patch(self):
        self.client_de(self.transporteur.gerant).patch(self.url(self.vehicule), {'entreprise': self.autre_transporteur.pk}, format='json')
        self.vehicule.refresh_from_db()
        self.assertEqual(self.vehicule.entreprise, self.transporteur)

    def test_proprietaire_supprime_et_admin_supprime_tout(self):
        self.assertEqual(self.client_de(self.admin).delete(self.url(self.vehicule_autre)).status_code, 204)
        self.assertEqual(self.client_de(self.admin).patch(self.url(self.vehicule), {'capacite_kg': 8000}, format='json').status_code, 200)
        self.assertEqual(self.client_de(self.transporteur.gerant).delete(self.url(self.vehicule)).status_code, 204)


class OffreApiTest(RessourcesBase):
    def url(self, offre=None):
        return f'/api/offres/{offre.pk}/' if offre else '/api/offres/'

    def test_visiteur_anonyme_recoit_401(self):
        c = APIClient()
        self.assertEqual(c.get(self.url()).status_code, 401)
        self.assertEqual(c.post(self.url(), self.corps_offre(), format='json').status_code, 401)
        self.assertEqual(c.delete(self.url(self.offre)).status_code, 401)

    def test_creation_deduit_le_transporteur_et_impose_le_statut(self):
        reponse = self.client_de(self.transporteur.gerant).post(
            self.url(), self.corps_offre(statut='acceptee', transporteur=self.autre_transporteur.pk), format='json')
        self.assertEqual(reponse.status_code, 201)
        offre = Offre.objects.get(pk=reponse.data['id'])
        self.assertEqual(offre.transporteur, self.transporteur)
        self.assertEqual(offre.statut, 'proposee')
        self.exp_ouverte.refresh_from_db()
        self.assertEqual(self.exp_ouverte.statut, 'publiee')

    def test_creation_reservee_aux_transporteurs(self):
        for utilisateur in (self.chargeur.gerant, self.admin):
            self.assertEqual(self.client_de(utilisateur).post(self.url(), self.corps_offre(), format='json').status_code, 403)
        self.assertFalse(Offre.objects.filter(expedition=self.exp_ouverte).exists())

    def test_vehicule_dun_autre_transporteur_refuse(self):
        reponse = self.client_de(self.transporteur.gerant).post(self.url(), self.corps_offre(vehicule=self.vehicule_autre.pk), format='json')
        self.assertEqual(reponse.status_code, 400)
        # message du serializer (comparaison vehicule.entreprise / request.user.entreprise), pas celui du modele
        self.assertIn("n'appartient pas à votre entreprise", str(reponse.data['vehicule']))
        self.assertFalse(Offre.objects.filter(expedition=self.exp_ouverte).exists())

    def test_regles_du_modele_donnent_400_et_pas_500(self):
        c = self.client_de(self.transporteur.gerant)
        self.assertEqual(c.post(self.url(), self.corps_offre(), format='json').status_code, 201)
        # doublon : une seule offre proposee par transporteur et par expedition
        self.assertEqual(c.post(self.url(), self.corps_offre(prix='650.00'), format='json').status_code, 400)
        # expedition qui ne recoit plus d'offres
        fermee = self.nouvelle_expedition(statut='annulee')
        self.assertEqual(c.post(self.url(), self.corps_offre(expedition=fermee.pk), format='json').status_code, 400)

    def test_visibilite_selon_le_role(self):
        # une offre de l'autre transporteur sur une autre expedition de l'autre chargeur
        autre_exp = self.nouvelle_expedition(entreprise=self.autre_chargeur)
        offre_autre = Offre.objects.create(prix=500, delai_jours=2, expedition=autre_exp,
                                           transporteur=self.autre_transporteur, vehicule=self.vehicule_autre)

        def ids(utilisateur):
            reponse = self.client_de(utilisateur).get(self.url())
            self.assertEqual(reponse.status_code, 200)
            return {o['id'] for o in reponse.data}

        self.assertEqual(ids(self.transporteur.gerant), {self.offre.pk})
        self.assertEqual(ids(self.autre_transporteur.gerant), {offre_autre.pk})
        self.assertEqual(ids(self.chargeur.gerant), {self.offre.pk})
        self.assertEqual(ids(self.autre_chargeur.gerant), {offre_autre.pk})
        self.assertEqual(ids(self.admin), {self.offre.pk, offre_autre.pk})

    def test_offre_invisible_renvoie_404(self):
        c = self.client_de(self.autre_transporteur.gerant)
        self.assertEqual(c.get(self.url(self.offre)).status_code, 404)
        self.assertEqual(c.patch(self.url(self.offre), {'prix': '1.00'}, format='json').status_code, 404)
        self.assertEqual(c.delete(self.url(self.offre)).status_code, 404)
        self.assertEqual(self.client_de(self.autre_chargeur.gerant).get(self.url(self.offre)).status_code, 404)
        self.assertTrue(Offre.objects.filter(pk=self.offre.pk).exists())

    def test_le_chargeur_voit_mais_ne_modifie_pas(self):
        c = self.client_de(self.chargeur.gerant)
        self.assertEqual(c.get(self.url(self.offre)).status_code, 200)
        self.assertEqual(c.patch(self.url(self.offre), {'prix': '1.00'}, format='json').status_code, 403)
        self.assertEqual(c.delete(self.url(self.offre)).status_code, 403)
        self.offre.refresh_from_db()
        self.assertEqual(self.offre.prix, 800)

    def test_proprietaire_modifie_et_supprime(self):
        c = self.client_de(self.transporteur.gerant)
        self.assertEqual(c.patch(self.url(self.offre), {'prix': '750.00'}, format='json').status_code, 200)
        self.offre.refresh_from_db()
        self.assertEqual(self.offre.prix, 750)
        self.assertEqual(c.delete(self.url(self.offre)).status_code, 204)

    def test_statut_et_transporteur_non_modifiables_par_patch(self):
        self.client_de(self.transporteur.gerant).patch(
            self.url(self.offre), {'statut': 'acceptee', 'transporteur': self.autre_transporteur.pk}, format='json')
        self.offre.refresh_from_db()
        self.assertEqual(self.offre.statut, 'proposee')
        self.assertEqual(self.offre.transporteur, self.transporteur)
        self.expedition.refresh_from_db()
        self.assertEqual(self.expedition.statut, 'publiee')

    def test_modifier_le_vehicule_vers_celui_dun_autre_est_refuse(self):
        reponse = self.client_de(self.transporteur.gerant).patch(self.url(self.offre), {'vehicule': self.vehicule_autre.pk}, format='json')
        self.assertEqual(reponse.status_code, 400)

    def test_admin_modifie_et_supprime(self):
        c = self.client_de(self.admin)
        self.assertEqual(c.patch(self.url(self.offre), {'prix': '600.00'}, format='json').status_code, 200)
        self.assertEqual(c.delete(self.url(self.offre)).status_code, 204)


class OffresDUneExpeditionTest(RessourcesBase):
    def url(self):
        return f'/api/expeditions/{self.expedition.pk}/offres/'

    def test_anonyme_recoit_401(self):
        self.assertEqual(APIClient().get(self.url()).status_code, 401)

    def test_chargeur_proprietaire_et_admin_voient_les_offres(self):
        for utilisateur in (self.chargeur.gerant, self.admin):
            reponse = self.client_de(utilisateur).get(self.url())
            self.assertEqual(reponse.status_code, 200)
            self.assertEqual([o['id'] for o in reponse.data], [self.offre.pk])

    def test_les_autres_utilisateurs_recoivent_403(self):
        # y compris le transporteur auteur de l'offre : l'endpoint revele les prix de tous les concurrents
        for utilisateur in (self.autre_chargeur.gerant, self.transporteur.gerant, self.autre_transporteur.gerant):
            self.assertEqual(self.client_de(utilisateur).get(self.url()).status_code, 403)


class EntrepriseApiTest(RessourcesBase):
    def test_anonyme_recoit_401(self):
        self.assertEqual(APIClient().get('/api/entreprises/').status_code, 401)

    def test_lecture_pour_tout_utilisateur_connecte(self):
        for utilisateur in (self.chargeur.gerant, self.transporteur.gerant):
            c = self.client_de(utilisateur)
            reponse = c.get('/api/entreprises/')
            self.assertEqual(reponse.status_code, 200)
            self.assertEqual(c.get(f'/api/entreprises/{self.chargeur.pk}/').status_code, 200)
        self.assertNotIn('gerant', reponse.data[0])

    def test_lecture_seule(self):
        c = self.client_de(self.admin)
        corps = {'raison_sociale': 'X', 'matricule_fiscal': '1234567AAM000', 'type_entreprise': 'chargeur', 'adresse': 'adresse assez longue pour passer'}
        self.assertEqual(c.post('/api/entreprises/', corps, format='json').status_code, 405)
        self.assertEqual(c.patch(f'/api/entreprises/{self.chargeur.pk}/', {'raison_sociale': 'Pirate'}, format='json').status_code, 405)
        self.assertEqual(c.delete(f'/api/entreprises/{self.chargeur.pk}/').status_code, 405)
