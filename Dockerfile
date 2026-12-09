# Dockerfile for the news application (Django)

# Small official Python image as the base
FROM python:3.12-slim

# Do not write .pyc files and print output straight to the console
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Allow the app to be reached from outside the container (demo setting).
# For a real deployment set this to your own domain name(s).
ENV DJANGO_ALLOWED_HOSTS=*

# Folder inside the container where the project will live
WORKDIR /app

# Install the dependencies first so Docker can cache this layer
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the project files into the container
COPY . .

# The Django development server listens on this port
EXPOSE 8000

# Create the database tables, then start the server
CMD ["sh", "-c", "python manage.py migrate && python manage.py runserver 0.0.0.0:8000"]
