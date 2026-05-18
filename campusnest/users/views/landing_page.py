from django.shortcuts import render
from django.views.generic import View

class LandingPageView(View):
    template_name = "campusnest/home/pages/landing-page/index.html"
    
    def get(self, request):
        return render(request, self.template_name)