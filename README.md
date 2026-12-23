# Nutanix CLI 실습 시뮬레이터

**Python 3.9+ · 표준 라이브러리 · 14개 실습**　·　[상세 설명서](nutanix%20cli/README.md)　·　[실습 폴더](nutanix%20cli/)

점프호스트에서 가상 클러스터에 접속해 **통신, 서비스 상태, 클러스터 건강도**를 차례로 확인합니다. 기본 점검을 익힌 뒤 노드 증설과 VM 이관, 스토리지 장애 대응까지 연습할 수 있습니다.

## 빠른 시작

Windows에서 저장소를 내려받고 최상위 폴더에서 PowerShell을 엽니다. Python이 설치되어 있다면 아래 명령을 한 줄씩 실행하세요.

```powershell
cd "nutanix cli"
python run.py
```

## 첫 실습 · Ping이 성공하면 클러스터도 정상일까요?

`jumphost:~$`가 표시되면 시뮬레이터 안에서 한 줄씩 입력합니다.

```text
lab list
lab start 1
lab steps
```

화면에 나온 대상과 접속 위치를 확인하고 세 가지 점검 결과를 비교하세요.

| 점검 | 확인할 질문 |
| --- | --- |
| Ping | 대상 IP에서 응답이 돌아오나요? |
| `cluster status` | CVM별로 멈춘 서비스가 있나요? |
| NCC | 추가로 조사할 경고가 있나요? |

`lab check`로 수행 결과를 채점합니다. 빠뜨린 단계는 `lab hint`로 확인하고, 풀이를 비교할 때는 `lab solve`로 모범 절차를 실행하세요.

> [!TIP]
> 진행 상태는 `.nxlab_state.json`에 저장됩니다. 이어서 하려면 프로그램만 다시 여세요. `lab start N`과 `reset`은 상태를 초기화합니다.

## 학습 경로

| Lab | 주제 | 참고 자료 |
| --- | --- | --- |
| 1–3 | 기본 점검, 노드 확장, VM 이동 | [장비 구성과 가정](nutanix%20cli/docs/08_devices_and_assumptions.md) |
| 4–6 | 디스크 교체, 유지보수 모드, Drain 지연 | [명령어와 실행 위치](nutanix%20cli/docs/03_command_reference.md) |
| 7–11 | 용량 부족, CVM·VM 무응답, ONTAP 장애 | [장애 대응](nutanix%20cli/docs/04_troubleshooting.md) |
| 12 | VMware에서 Nutanix로 이전 | [Move 실습](nutanix%20cli/docs/06_migration_vmware_to_nutanix.md) |
| 13–14 | 기존 노드 제거와 신규 클러스터 이관 비교 | [하드웨어 교체](nutanix%20cli/docs/07_migration_old_to_new_hw.md) |

[전체 실습 순서](nutanix%20cli/docs/02_lab_order.md) · [작업 전 체크리스트](nutanix%20cli/docs/05_variables_checklist.md)

가상 장비의 출력과 명령 구문은 실제 버전과 다를 수 있습니다. 운영 작업 전에는 해당 버전의 공식 문서를 확인하세요.

---

**실습 시리즈**　 **Nutanix CLI** · [ONTAP CLI](https://github.com/sunwoopark1213-rgb/netapp-cli) · [PHP2Shell](https://github.com/sunwoopark1213-rgb/PHP2shell-cli) · [인프라 현장 작업](https://github.com/sunwoopark1213-rgb/infra-NOP-cli)
