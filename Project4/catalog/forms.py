from django import forms

from .models import Product


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "description"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5}),
        }
