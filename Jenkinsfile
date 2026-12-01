pipeline {
  agent any
  environment { IMAGE = "payments-api-gateway:${env.BUILD_NUMBER}" }
  stages {
    stage('Setup') { steps { sh 'python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt' } }
    stage('Test')  { steps { sh '. .venv/bin/activate && python -m pytest -q --junitxml=report.xml' }
                     post { always { junit 'report.xml' } } }
    stage('Build image') { steps { sh 'docker build -t $IMAGE .' } }
    stage('Smoke test') {
      steps { sh '''
        cid=$(docker run -d -p 18000:8000 $IMAGE)
        trap "docker rm -f $cid" EXIT
        for i in $(seq 1 20); do curl -fs http://127.0.0.1:18000/health && break; sleep 1; done
        scripts/smoke_test.sh http://127.0.0.1:18000
      ''' }
    }
    stage('Deploy') { when { branch 'main' } steps { sh 'scripts/deploy.sh ${BUILD_NUMBER}' } }
  }
}
