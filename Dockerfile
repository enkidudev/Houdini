
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install Python dependencies.
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy Houdini's source code.
COPY main.py .
COPY houdini/ ./houdini/

# Create an unprivileged runtime user.
RUN groupadd --gid 10001 houdini \
    && useradd --uid 10001 --gid houdini \
       --no-create-home houdini \
    && mkdir -p /app/data \
    && chown -R houdini:houdini /app

USER houdini

EXPOSE 2222

# Generate a host key if necessary, then launch Houdini.
CMD ["sh", "-c", "python -m houdini.bootstrap && exec python main.py"]
