from django.urls import path
from . import views, sample

urlpatterns = [
    path('all/',views.all_packages), 
    # path('filter/', views.get_package),
    path('search/',views.search_packages),
    path('test-cors/', sample.test_cors),
]
