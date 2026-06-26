from django.urls import path



from cases import views



# App namespace for reverse URL lookups
app_name = "cases"



# Page and API routes for cases (list, intake, export, detail)
urlpatterns = [

    path("", views.case_list, name="list"),

    path("intake/", views.case_intake, name="intake"),

    path("import/", views.csv_import, name="import"),

    path("activity/", views.activity_log, name="activity"),

    path("export/", views.export_cases_csv, name="export"),

    path("export/pdf/", views.export_cases_pdf, name="export_pdf"),

    path("interventions/", views.intervention_priority_list, name="intervention_list"),

    path("risk-policy/", views.risk_policy_edit, name="risk_policy"),

    path("risk-monitoring/", views.risk_monitoring, name="risk_monitoring"),

    path("<slug:case_code>/export/pdf/", views.export_case_pdf, name="export_case_pdf"),

    path("<slug:case_code>/", views.case_detail, name="detail"),

]

