from django.views.generic import View
from django.shortcuts import render

class Error400View(View):
    def get(self, request, exception=None):
        return render(request, 'campusnest/errors/500.html', status=400)

class Error403View(View):
    def get(self, request, exception=None):
        return render(request, 'campusnest/errors/403.html', status=403)

class Error404View(View):
    def get(self, request, exception=None):
        return render(request, 'campusnest/errors/404.html', status=404)

class Error500View(View):
    def get(self, request, *args, **kwargs):
        return render(request, 'campusnest/errors/500.html', status=500)