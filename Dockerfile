FROM 606212394872.dkr.ecr.us-east-1.amazonaws.com/ds-python:3.13-slim AS base

WORKDIR /app

RUN useradd -m nonrootuser

RUN mkdir -p /app /home/nonrootuser/.aws && \
    chown -R nonrootuser:nonrootuser /app /home/nonrootuser/.aws

RUN mkdir -p /root/.aws

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    build-essential \
    unzip \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Instalar CARGO para integrar ds-message handler con python 3.13
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- --default-toolchain stable -y

# Configurar el entorno de Rust para el usuario actual
ENV PATH="/root/.cargo/bin:${PATH}"

RUN cargo --version

# Instalar AWS CLI
RUN curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip" && \
    unzip -q awscliv2.zip && \
    ./aws/install && \
    rm -rf awscliv2.zip aws

ARG AWS_ACCESS_KEY_ID
ARG AWS_SECRET_ACCESS_KEY
ARG AWS_SESSION_TOKEN
ENV AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}
ENV AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}
ENV AWS_SESSION_TOKEN=${AWS_SESSION_TOKEN}

RUN aws codeartifact login --tool pip --repository ds-copan-artifact --domain dralmey --domain-owner 606212394872 --region us-east-1

COPY requirements.txt ./

RUN pip install --upgrade pip

RUN pip install --no-cache-dir -r requirements.txt

FROM 606212394872.dkr.ecr.us-east-1.amazonaws.com/ds-python:3.13-slim  AS final

ENV PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python

RUN useradd -m nonrootuser

WORKDIR /app

COPY --from=base /usr/local/lib/python3.13/site-packages/ /usr/local/lib/python3.13/site-packages/

COPY ./src /app

COPY global-bundle.pem /app/global-bundle.pem

RUN chown -R nonrootuser:nonrootuser /app
USER nonrootuser

CMD ["python", "app.py"]