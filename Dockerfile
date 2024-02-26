FROM 606212394872.dkr.ecr.us-east-1.amazonaws.com/ds-python:3.11-slim AS base

WORKDIR /app

RUN mkdir -p /root/.aws

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    build-essential \
    unzip \
    curl \
    && rm -rf /var/lib/apt/lists/*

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

FROM 606212394872.dkr.ecr.us-east-1.amazonaws.com/ds-python:3.11-slim  AS final
 
ENV PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
ARG AWS_ACCESS_KEY_ID
ARG AWS_SECRET_ACCESS_KEY
ARG AWS_SESSION_TOKEN
ENV AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}
ENV AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}
ENV AWS_SESSION_TOKEN=${AWS_SESSION_TOKEN}

WORKDIR /app 

COPY --from=base /usr/local/lib/python3.11/site-packages/ /usr/local/lib/python3.11/site-packages/

COPY ./src /app

CMD ["python", "app.py"]