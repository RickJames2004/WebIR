from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('', views.pantalla_registro, name='pantalla_registro'),
    path('api/buscar_estudiante/', views.buscar_estudiante, name='buscar_estudiante'),
    path('estudiantes/<str:dni>/foto/', views.foto_estudiante, name='foto_estudiante'),
    path('api/confirmar_ingreso/', views.confirmar_ingreso, name='confirmar_ingreso'),
    path('estudiantes/<str:dni>/codigo-barras/', views.codigo_barras_estudiante, name='codigo_barras_estudiante'),
    path('login/', views.iniciar_sesion, name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    # Panel de métricas y reportes
    path('dashboard/', views.dashboard, name='dashboard'),
    path('exportar_reporte/', views.exportar_reporte_csv, name='exportar_reporte_csv'),
    path('sincronizar/', views.sincronizar_supabase, name='sincronizar_supabase'),
]