from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, FormView, ListView, UpdateView

from .forms import ProductForm
from .models import Product


class SignUpView(FormView):
    template_name = "registration/signup.html"
    form_class = UserCreationForm
    success_url = reverse_lazy("login")

    def form_valid(self, form):
        form.save()
        return super().form_valid(form)


class ProductListView(LoginRequiredMixin, ListView):
    template_name = "catalog/product_list.html"
    context_object_name = "products"

    def get_queryset(self):
        return Product.objects.filter(owner=self.request.user)


class ProductCreateView(LoginRequiredMixin, CreateView):
    template_name = "catalog/product_form.html"
    form_class = ProductForm
    success_url = reverse_lazy("product_list")
    extra_context = {"page_title": "Add product"}

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class ProductUpdateView(LoginRequiredMixin, UpdateView):
    template_name = "catalog/product_form.html"
    form_class = ProductForm
    success_url = reverse_lazy("product_list")
    extra_context = {"page_title": "Edit product"}

    def get_queryset(self):
        return Product.objects.filter(owner=self.request.user)
