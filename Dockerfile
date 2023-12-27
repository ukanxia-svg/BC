FROM python:3.11-slim AS base

WORKDIR /app

RUN mkdir -p /root/.aws

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    build-essential \
    unzip \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Instalar AWS CLI
RUN curl "https://d1vvhvl2y92vvt.cloudfront.net/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
RUN unzip awscliv2.zip
RUN ./aws/install
RUN rm -rf awscliv2.zip aws

ARG AWS_ACCESS_KEY_ID
ARG AWS_SECRET_ACCESS_KEY

# comentar las lineas siguientes para instancia de ec2 
# es temporal hasta que se configure un registro de docker privado
RUN aws configure set aws_access_key_id ${AWS_ACCESS_KEY_ID} > /dev/null 2>&1 && \
    aws configure set aws_secret_access_key ${AWS_SECRET_ACCESS_KEY} > /dev/null 2>&1 && \
    aws configure set default.region us-east-1 > /dev/null 2>&1 

RUN aws codeartifact login --tool pip --repository copan-repository --domain copanit --domain-owner 169123383732 --region us-east-1

COPY requirements.txt ./

RUN pip install --upgrade pip

RUN pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim  AS final
 
WORKDIR /app 

COPY --from=base /usr/local/lib/python3.11/site-packages/ /usr/local/lib/python3.11/site-packages/

RUN pip install uvicorn

COPY ./src /app

CMD ["python", "app.py"]