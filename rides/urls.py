from django.urls import path

from . import views

urlpatterns = [
    path("estimate/", views.EstimateView.as_view(), name="rides-estimate"),
    path("book/", views.BookRideView.as_view(), name="rides-book"),
    path("history/", views.RideHistoryView.as_view(), name="rides-history"),
    path("summary/", views.PassengerSummaryView.as_view(), name="rides-summary"),
    path("available/", views.AvailableRidesView.as_view(), name="rides-available"),
    path("<int:pk>/", views.RideDetailView.as_view(), name="rides-detail"),
    path("<int:pk>/accept/", views.AcceptRideView.as_view(), name="rides-accept"),
    path("<int:pk>/start/", views.StartRideView.as_view(), name="rides-start"),
    path("<int:pk>/complete/", views.CompleteRideView.as_view(), name="rides-complete"),
    path("<int:pk>/cancel/", views.CancelRideView.as_view(), name="rides-cancel"),
    path("<int:pk>/rate/", views.RateRideView.as_view(), name="rides-rate"),
    path("<int:pk>/pay/", views.PayRideView.as_view(), name="rides-pay"),
]
