# kube-agent Helm Chart 배포 및 설치 가이드

## 사전 환경 테스트
- 아래 명령어로 helm 버전 조회, 3.2 이상 지원
```shell
helm version
```
> version.BuildInfo{Version:"v3.x", GitCommit:"xxx", GitTreeState:"clean", GoVersion:"go1.20.8"}
- whatap helm repo 에 대한 네트워크 연결 테스트
```shell
curl https://whatap.github.io/helm/ping
```
> pong

## chart 설치
1. 와탭 Helm 레포지터리 추가
```shell
helm repo add whatap https://whatap.github.io/helm/
helm repo update
```

### kube 1.13.2 RBAC 변경 안내

1.13.2부터 K8s Agent와 OpenAgent ClusterRole의 기본 `nonResourceURLs`는 `["*"]`이며 verbs도 `["*"]`입니다. 이는 kube-apiserver의 모든 non-resource endpoint에 접근할 수 있는 넓은 권한입니다. 조직의 최소 권한 정책상 제한이 필요하면 설치 manifest의 해당 ClusterRole 규칙을 필요한 경로만 남기도록 별도 관리하십시오.

### Custom Resource 수집 설정

`collect_custom_resources`는 다음과 같이 동작합니다.

- 미지정 또는 빈 값(`null`): 환경변수를 넣지 않고 에이전트 기본값을 따릅니다.
- `true`: 마스터 에이전트에 `collect_custom_resources="true"`와 `collect_cr="true"`를 전달합니다.
- `false`: 마스터 에이전트에 `collect_custom_resources="false"`를 전달해 수집을 끕니다. `collect_cr` 환경변수는 넣지 않습니다.

1.13.3까지는 `false`로 지정해도 에이전트에 전달되지 않아 계속 수집했습니다. **`collect_custom_resources: false`가 있는 `values.yaml`로 1.13.4에 업그레이드하면 수집이 꺼집니다.** 예전 README와 `default-values.yaml` 예시에도 이 줄이 있었으니 업그레이드하기 전에 `values.yaml`을 확인하십시오. 지금처럼 수집하려면 이 줄을 지우거나 값을 비웁니다. 값을 적지 않은 설치는 바뀌지 않습니다.

`helm upgrade --reuse-values`는 1.13.3까지의 기본값 `false`를 그대로 가져옵니다. 직접 적은 값인지 구분할 수 없어서, 이 방법으로 업그레이드하면 `false`를 적용하지 않고 지금처럼 수집합니다. 수집을 끄려면 두 값을 함께 지정하십시오.

```bash
helm upgrade whatap-kube-agent whatap/kube --reuse-values \
  --set collect_custom_resources=false \
  --set collect_custom_resources_allow_false=true
```

2. values.yaml(설치에 필요한 기본 설정파일) 생성
- 기본 values.yaml 구성

```yaml
whatap:
  license:
  host:
  port:
hostNetworkEnabled: false
collect_apiserver_metric_by_leader: false
collect_custom_resources: # 미지정이면 에이전트 기본값 사용
collect_custom_resources_interval: 300000
addon:
  npm:
    enabled: false
  gpu:
    enabled: false
    image: "nvcr.io/nvidia/k8s/dcgm-exporter:2.1.8-2.4.0-rc.3-ubuntu18.04"
  apiserver_monitoring:
    enabled: false 
    client_tls_verify:
  etcd_monitoring:
    enabled: false
    etcd_ca_cert_path: "/etc/kubernetes/pki/etcd/ca.crt"
    etcd_client_cert_path: "/etc/kubernetes/pki/etcd/server.crt"
    etcd_client_key_path: "/etc/kubernetes/pki/etcd/server.key"
imagePullSecret:
  name:
containerRuntime: "containerd"
daemonSetNpm:
  name: whatap-npm-agent
  label: whatap-npm-agent
  containers:
    npmAgent:
      name: whatap-npm-agent
      image: "whatap/k8s_npm:latest"
      requests:
        memory: "300Mi"
        cpu: "200m"
      limits:
        memory: "350Mi"
        cpu: "200m"
daemonSet:
  name: whatap-node-agent
  label: whatap-node-agent
  tolerations:
    - key: "node-role.kubernetes.io/master"
      effect: NoSchedule
    - key: "node-role.kubernetes.io/control-plane"
      effect: NoSchedule
  affinity: {}
  initContainers:
    nodeDebugger:
      enabled: true
      name: whatap-node-debug
      image: "whatap/kube_mon"
  containers:
    nodeHelper:
      name: whatap-node-helper
      image: "whatap/kube_mon"
      requests:
        memory: "100Mi"
        cpu: "100m"
      limits:
        memory: "350Mi"
        cpu: "200m"
      envs:
        collect_nfs_disk_enabled: true
        collect_kube_node_process_metric_enabled: false
        collect_kube_node_process_metric_target_list: "kubelet,containerd,dockerd,crio,coredns,kube-proxy,aws-k8s-agent,kube-apiserver,etcd,kube-controller,kube-scheduler"
        debug: false
    nodeAgent:
      name: whatap-node-agent
      image: "whatap/kube_mon"
      requests:
        memory: "300Mi"
        cpu: "100m"
      limits:
        memory: "350Mi"
        cpu: "200m"
      envs:
        log_parser_containerd_std_enabled: false
        collect_kube_node_process_metric_enabled: false
        debug: false
        count_interval: 5000
deployment:
  name: whatap-master-agent
  label: whatap-master-agent
  replicas: 1
  tolerations:
    - key: "node-role.kubernetes.io/master"
      effect: NoSchedule
    - key: "node-role.kubernetes.io/control-plane"
      effect: NoSchedule
  affinity: {}
  containers:
    controlPlaneHelper:
      enabled: true
      debug: false
      name: whatap-control-plane-helper
      image: whatap/kube_mon
      port: 9496
      resources:
        requests:
          memory: "500Mi"
          cpu: "500m"
        limits:
          memory: "500Mi"
          cpu: "500m"
    masterAgent:
      name: whatap-master-agent
      image: "whatap/kube_mon"
      port: 6600
      resources:
        requests:
          memory: "300Mi"
          cpu: "100m"
        limits:
          memory: "350Mi"
          cpu: "200m"
      envs:
        debug: false
clusterrole:
  extraResources:
```

- 사용자 CONTAINER-RUNTIME 확인
```shell
kubectl get nodes -o wide
```
> ![containerRuntime.png](src/img/containerRuntime.png)
- values.yaml 
```yaml
containerRuntime: #CONTAINER-RUNTIME
  whatap:
    license: #WHATAP-LICENESE-KEY
    host: "13.124.11.223/13.209.172.35"
    port: "6600"
```

3. 에이전트 어플리케이션 설치  

에이전트를 처음 설치하는 사용자는 아래와 같이 설치
```shell
helm install whatap-kube-agent whatap/kube -f values.yaml
```
___기존 와탭 쿠버네티스 에이전트 사용자인 경우 clean install 을 위해 아래 명령어 입력___  
```shell
kubectl delete ns whatap-monitoring
kubectl delete clusterrole whatap
kubectl delete clusterrolebinding whatap
helm install whatap-kube-agent whatap/kube -f values.yaml
```
---
## 에이전트 업데이트 및 삭제
- release 업그레이드(와탭 쿠버네티스 에이전트 어플리케이션 업데이트)
```shell
helm upgrade whatap-kube-agent whatap/kube -f values.yaml
```
- release 삭제(와탭 쿠버네티스 에이전트 어플리케이션 삭제)
```shell
helm uninstall whatap-kube-agent
```

---
## 트러블 슈팅
### 문제: "whatap" already exists with the same configuration, skipping
#### 원인
- 이미 `whatap` 이라는 이름으로 다른 Helm 레포지터리가 추가되어 있는 경우.
#### 해결방법
- 기존에 존재하는 `whatap` 레포지터리 삭제후 설치 진행
```shell
helm repo remove whatap
```

### 문제: "Error: INSTALLATION FAILED: Unable to continue with install: Namespace "whatap-monitoring" in namespace "" exists and cannot be imported into the current release"
#### 원인:
- 이미 클러스터에 `whatap-monitoring` 이라는 네임스페이스가 존재, 사용자가 yaml 로 와탭 쿠버 에이전트를 이미 설치한 경우 발생
#### 해결방법 
- 기존에 존재하는 `whatap-monitoring` 및 관련 리소스 삭제

```shell
kubectl delete namespace whatap-monitoring
kubectl delete clusterrolebinding whatap
kubectl delete clusterrole whatap
```

### 문제: "Error: INSTALLATION FAILED: Unable to continue with install: ClusterRole "whatap" in namespace "" exists and cannot be imported into the current release"
#### 원인:
- 클러스터에 `clusterrole`,`clusterrolebinding` 리소스가 이미 존재
#### 해결방법
- 기존에 존재하는 관련 리소스 삭제
```shell
kubectl delete clusterrolebinding whatap
kubectl delete clusterrole whatap
```

---

## 추가 옵션 설정
와탭 쿠버네티스 에이전트를 설정하기 위한 `values.yaml` 파일 설정 항목입니다.

### DCGM ConfigMap 생성 제어·메트릭 추가/전체 대체

- kube 차트 1.13.3 설정: [DCGM 설정 가이드](charts/kube/README.md).
- whatap-operator 차트 1.9.12 설정: [Operator 차트 가이드](charts/whatap-operator/README.md).
- 두 차트 모두 `dcgmExporter.configMap.enabled`, `customMetrics`, `extraMetrics`를 사용합니다.
  kube 차트는 기존 `addon.gpu.enabled`도 true여야 ConfigMap과 exporter를 사용합니다.
  기존 기본값과 기본 메트릭 목록은 변경하지 않습니다.

### 주요 설정 항목
`values.yaml` 파일에서 사용자가 수정할 수 있는 주요 설정 항목 
Whatap, 컨테이너 런타임 선택, 에이전트 배포를 위한 `daemonSet`,`deployment`에 대한 옵션 설명

| Key                                                                  | Type | Default Value            | Description                                                                                                                                      |
|----------------------------------------------------------------------|------|--------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------|
| `whatap.license`                                                     | String | `# <license-key>`        | Whatap 라이센스 키                                                                                                                                    |
| `whatap.host`                                                        | String | `# <whatap-server-host>` | Whatap 서버의 호스트 주소                                                                                                                                |
| `whatap.port`                                                        | Int | `# <whatap-server-port>` | Whatap 포트 번호                                                                                                                                     |
| `whatap.port`                                                        | Int | `# <whatap-server-port>` | Whatap 포트 번호                                                                                                                                     |
| `containerRuntime`                                                   | String | `"docker"`               | 사용 중인 컨테이너 런타임. `"docker"`, `"containerd"`, `"crio"` 중 선택                                                                                        |
| `imagePullSecret.name`                                               | String | `null`                   | imagePullSecret                                                                                                                                  |
| `daemonSet.name`                                                     | String | `whatap-node-agent`      | DaemonSet의 이름                                                                                                                                    |
| `daemonSet.label`                                                    | String | `whatap-node-agent`      | DaemonSet에 지정할 라벨                                                                                                                                |
| `daemonSet.initContainers.nodeDebugger.enabled`                      | Bool | `true`                   | Whatap 노드 디버거 컨테이너 활성화 여부                                                                                                                        |
| `daemonSet.containers.nodeHelper.image`                              | String | `whatap/kube_mon`        | nodeHelper 컨테이너의 이미지.                                                                                                                            |
| `daemonSet.containers.nodeHelper.requests.memory`                    | String | `100Mi`                  | nodeHelper MEMORY request                                                                                                                        |
| `daemonSet.containers.nodeHelper.requests.cpu`                       | String | `100m`                   | nodeHelper CPU request                                                                                                                           |
| `daemonSet.containers.nodeHelper.limits.memory`                      | String | `350Mi`                  | nodeHelper MEMORY limit                                                                                                                          |
| `daemonSet.containers.nodeHelper.limits.cpu`                         | String | `200m`                   | nodeHelper CPU limit                                                                                                                             |
| `daemonSet.containers.nodeAgent.image`                               | String | `whatap/kube_mon`        | nodeAgent 컨테이너의 이미지                                                                                                                              |
| `daemonSet.containers.nodeAgent.requests.memory`                     | String | `300Mi`                  | nodeAgent MEMORY request                                                                                                                         |
| `daemonSet.containers.nodeAgent.requests.cpu`                        | String | `100m`                   | nodeAgent CPU request                                                                                                                            |
| `daemonSet.containers.nodeAgent.limits.memory`                       | String | `350Mi`                  | nodeAgent MEMORY limit                                                                                                                           |
| `daemonSet.containers.nodeAgent.limits.cpu`                          | String | `200m`                   | nodeAgent CPU limit                                                                                                                              |
| `deployment.name`                                                    | String | `whatap-master-agent`    | Deployment의 이름                                                                                                                                   |
| `deployment.label`                                                   | String | `whatap-master-agent`    | Deployment에 지정할 라벨                                                                                                                               |
| `deployment.replicas`                                                | Int | `1`                      | Deployment의 replica 수                                                                                                                            |
| `deployment.containers.controlPlaneHelper.enabled`                   | Boolean | `true`                   | whatap-control-plane-helper 컨테이너를 활성화 여부                                                                                                         |
| `deployment.containers.controlPlaneHelper.image`                     | String | `"whatap/kube_mon"`      | controlPlaneHelper 컨테이너의 이미지                                                                                                                     |
| `deployment.containers.controlPlaneHelper.port`                      | String | `9496`                   | controlPlaneHelper 컨테이너의 포트 번호입니다                                                                                                                |
| `deployment.containers.controlPlaneHelper.resources.requests.memory` | String | `"300Mi"`                | controlPlaneHelper 컨테이너 MEMORY request                                                                                                           |
| `deployment.containers.controlPlaneHelper.resources.requests.cpu`    | String | `"100m"`                 | controlPlaneHelper 컨테이너 CPU request                                                                                                              |
| `deployment.containers.controlPlaneHelper.resources.limits.memory`   | String | `"350Mi"`                | controlPlaneHelper 컨테이너 MEMORY limit                                                                                                             |
| `deployment.containers.controlPlaneHelper.resources.limits.cpu`      | String | `"200m"`                 | controlPlaneHelper 컨테이너 CPU limit                                                                                                                |
| `deployment.containers.masterAgent.name`                             | String | `whatap-master-agent`    | masterAgent 컨테이너 이름                                                                                                                              |
| `deployment.containers.masterAgent.image`                            | String | `"whatap/kube_mon"`      | masterAgent 컨테이너 이미지                                                                                                                             |
| `deployment.containers.masterAgent.port`                             | Int | `6600`                   | masterAgent 컨테이너 포트 번호                                                                                                                           |
| `deployment.containers.masterAgent.resources.requests.memory`        | String | `"300Mi"`                | masterAgent 컨테이너 MEMORY request                                                                                                                  |
| `deployment.containers.masterAgent.resources.requests.cpu`           | String | `"100m"`                 | masterAgent 컨테이너 CPU request                                                                                                                     |
| `deployment.containers.masterAgent.resources.limits.memory`          | String | `"350Mi"`                | masterAgent 컨테이너 MEMORY limit                                                                                                                    |
| `deployment.containers.masterAgent.resources.limits.cpu`             | String | `"200m"`                 | masterAgent 컨테이너 CPU request                                                                                                                     |
| `gpuEnabled`                                                         | Boolean | `false`                  | Enables GPU if set to `true`. This is used to enable hardware acceleration for applications that support it.                                     |
| `istioEnabled`                                                       | Boolean | `false`                  | Enables Istio automatic injection if set to `true`. This is useful for deploying applications that benefit from Istio's service mesh capabilities. |
| `k8sOldVersion`                                                      | Boolean | `false`                  | Set to `true` if using an older version of Kubernetes. This helps in managing compatibility issues with deprecated features.                     |

### 구성 예시

`values.yaml` 을 이용한 주요 구성 수정 방법

#### Whatap 기본 설정
```yaml
whatap:
  license: "라이선스 키 입력"
  host: "와탭 수집서버 호스트 입력"
  port: "와탭 수집서버 포트 입력"
```

#### tolerations 설정 가이드
- pre-requirement : whatap/kube 차트 1.8.43 이상 버전
- `values.yaml` 예시:

```yaml
daemonSet:
  tolerations:
    - key: node-role.kubernetes.io/master
      effect: NoSchedule
    - key: node-role.kubernetes.io/control-plane
      effect: NoSchedule
```

```yaml
deployment:
  tolerations:
    - key: node-role.kubernetes.io/master
      effect: NoSchedule
    - key: node-role.kubernetes.io/control-plane
      effect: NoSchedule
```

#### Node Affinity 설정 방법
- pre-requirement : whatap/kube 차트 1.8.54 이상 버전
- Affinity 설정은 다음과 같이 Kubernetes 기본 문법과 동일하게 작성하면 됩니다.
- [Affinity 관련 쿠버네티스 공식 문서](https://kubernetes.io/docs/tasks/configure-pod-container/assign-pods-nodes-using-node-affinity/) 
- `values.yaml` 예시:
```yaml
deployment:
    affinity:
      nodeAffinity:
        requiredDuringSchedulingIgnoredDuringExecution:
          nodeSelectorTerms:
            - matchExpressions:
                - key: disktype
                  operator: In
                  values:
                    - ssd
```

#### log - containerStdOut 설정 방법
- pre-requirement : whatap/kube 차트 1.8.57 이상 버전
```yaml
logsink_enabled: true
```

#### log - 로그 필터 옵션
- pre-requirement : whatap/kube 차트 1.8.57 이상 버전
- [로그 필터 설정 메뉴얼](https://docs.whatap.io/log/log-k8s#%EB%A1%9C%EA%B7%B8-%ED%95%84%ED%84%B0-%EC%98%B5%EC%85%98)
- ex) 아래와 같이 설정할 경우 infra, monitoring 네임스페이스의 로그가 수집되고, podName에 prod가 포함된 로그는 제외됩니다.
```yaml
log_filter_enabled: true
log_filter_allow_list: "*_infra_*, *_monitoring_*"
log_filter_deny_list: "*prod*_*_*"
```


### 에이전트가 설치될 namespace 를 지정할 경우 아래의 방법으로 설치할 수 있습니다.
#### pre-requirement : whatap/kube 차트 1.7.11 이상 버전
```shell
helm search repo whatap --version '>=1.7.11'
```

결과확인
```shell
# 1.7.11 이상인 경우 다음과 같이 출력됨
NAME            CHART VERSION   APP VERSION     DESCRIPTION                               
whatap/kube     1.7.11          1.0             Whatap monitoring components on Kubernetes

# 1.7.11 미만인 경우 다음과 같이 출력됨(helm repo update 로 차드 업데이트) 
No results found
```

1.8.88 이상 버전인 경우 아래 명령어를 통해 에이전트가 설치될 namespace 를 지정할 수 있습니다.
```shell
helm install whatap-kube-agent whatap/kube --create-namespace --namespace <namespace>
```

### 

---

## 배포

### 1. 차트 검사- 차트 형식, 문법 사전테스트
```shell
helm lint charts/kube
```

> ==> Linting . 1 chart(s) linted, 0 chart(s) failed

### 2. 차트 디버깅- 실제 어플리케이션 배포시 문제 발생 여부 체크
```shell
helm install whatap-kube-agent charts/kube --dry-run --debug
```

### 3. 차트 패키징
```shell
helm package charts/kube/
```

### 3.현재 디렉토리에 있는 Helm 차트로부터 인덱스 파일 생성
```shell
helm repo index --url https://whatap.github.io/helm/ --merge index.yaml .
```

### 기타 도움말

```shell
## revision 에서 사용하는 values.yaml 확인
helm get values whatap-kube-agent --revision=<조회할 revision>

```
---
## 차트 구조
```shell
└── kube
    ├── Chart.yaml
    ├── README.md
    ├── index.yaml
    ├── templates
    │   ├── clusterrole.yaml
    │   ├── clusterrolebinding.yaml
    │   ├── configmap-master.yaml
    │   ├── configmap-node.yaml
    │   ├── daemonset.yaml
    │   ├── deployment.yaml
    │   ├── service.yaml
    │   └── serviceaccount.yaml
    ├── values.yaml
    └── kube-*.tgz
```

