"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from EntrepriseApp.views import InscriptionView
from EntrepriseApp.view_api import EntrepriseViewSet
from ExpeditionsApp.view_api import ExpeditionViewSet
from OffresApp.view_api import OffreViewSet
from VehiculesApp.view_api import VehiculeViewSet
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
router = DefaultRouter()
router.register(r'expeditions', ExpeditionViewSet, basename='expedition')
router.register(r'vehicules', VehiculeViewSet, basename='vehicule')
router.register(r'offres', OffreViewSet, basename='offre')
router.register(r'entreprises', EntrepriseViewSet, basename='entreprise')


admin.site.site_header = "TransConnect — Espace opérations"
admin.site.site_title = "TransConnect Admin"
admin.site.index_title = "Pilotage des expéditions, offres et flotte"

urlpatterns = [
    path('api-auth/', include('rest_framework.urls')),
    path('api/auth/token/', obtain_auth_token),
    path('api/auth/jwt/', TokenObtainPairView.as_view()),
    path('api/auth/jwt/refresh/', TokenRefreshView.as_view()),
    path('api/', include(router.urls)),
    path('admin/', admin.site.urls),
    path('', RedirectView.as_view(pattern_name='expeditions:liste'), name='accueil'),
    path('expeditions/', include('ExpeditionsApp.urls')),
    path('vehicules/', include('VehiculesApp.urls')),
    path('offres/', include('OffresApp.urls')),
    path('entreprises/', include('EntrepriseApp.urls')),
    path('comptes/inscription/', InscriptionView.as_view(), name='inscription'),
    path('comptes/', include('django.contrib.auth.urls')),
]
