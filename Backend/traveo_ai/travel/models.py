from django.db import models
class Package(models.Model):
    destination = models.CharField(max_length=100)
    type  =models.CharField(max_length=100)
    start_date = models.DateField()
    end_date = models.DateField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    airline = models.CharField(max_length=100)
    hotel = models.CharField(max_length=100)    

    def ___str__(self):
        return f'{self.destination} - {self.type} ~({self.price})'
    
