import random                                                           
import time
import os
from gameCharacter import Warrior, Rogue, Magician                                               # 캐릭터 받아오기 위함


class Game :
    def __init__(self):                                                 # 라운드 1 초기
        self.round = 1          
        self.player = None                                              # 플레이어 없음(초기화)
        self.other = None                                               # 적 없음(초기화)

    def display(self):                                                  # 현재 상황 디스플레이 함수
        print("=" * 30)                                                 # =를 30개 복사 출력
        print(f"ROUND {self.round}")                                    # 라운드 표시
        print("-" * 30)                                                 # -를 30개 복사 출략
        print(f"{self.name} HP: {self.player.hp} / {self.player.max_hp}")   #  플레이어 상태 화면(플레이어 현재 hp / 플레이어 최대 hp_ 
        print(f"적 HP: {self.other.hp} / {self.other.max_hp}")           # 에너미 상태 화면(에너미 현재 hp / 에너미 최대 hp)
        print("=" * 30)                                                 # =를 30개 복사 출력

    def player_action(self):                                            # 플레이어 행동 함수
        while True:                                                     # 조건이 맞을 때 반복
            print("1. 공격")                                             # 공격 출력
            print("2. 회복")                                             # 회복 출력
            choice = input("행동을 선택하세요: ")                          # 행동을 선택하라는 플레이어 입력을 변수 choice에 저장

            if choice == "1":                                            # 만약 choice가 1일때
                hp_before = self.other.hp
                self.player.attack(self.other)                           # 플레이어가 캐릭터 메소드에 attack을 에너미에게 한다.
                damage = hp_before - self.other.hp
                print(f"{self.player.name}이(가) 적에게 {damage} 데미지를 주었다!")

                break                                                    # 끝   
            elif choice == "2":                                          # 만약 choice가 2일때
                hp_before = self.player.hp
                self.player.heal()                                       # 플레이어가 캐릭터 매소드에 heal을 실행
            
                recovery = self.player.hp - hp_before                    # 실제로 회복한 HP 계산
                print(f"{self.player.name}이(가) {recovery}을(를) 회복했다!")
                break                                                    # 탈출
            else:
                print("잘못된 입력입니다. 다시 선택하세요.")                  # 그 이외에 번호를 입력했을시의 예외처리 항목

    def enemy_action(self):                                              # 적의 행동 함수
        choice = random.choice(["attack", "heal"])                       # 변수 choice에 랜덤으로 attack과 heal 메소드를 뽑아 저장


        if choice == "attack":                                           # 변수 choice에 attack이 있는 경우
            hp_before = self.player.hp
            self.other.attack(self.player)                               # 플레이어에게 에너미가 공격
            damage = hp_before - self.player.hp
            print(f"적이(가) {self.player.name}에게 {damage} 데미지를 주었다!")
        else:                                                            # 에너미가 힐
            hp_before = self.other.hp
            self.other.heal()    
            recovery = self.other.hp - hp_before                                        
            print(f"{self.player.name}이(가) HP {recovery}을(를) 회복했다!")

    def run(self):
        characters = [Warrior, Rogue, Magician]                                   # 캐릭터 시트 받아오는 부분
        while True:
            print(f"\nROUND {self.round} 시작!")

            if self.round == 1:                                         # 새로운 캐릭터 생성
                print("캐릭터를 선택해주세요.")
                print(f"1. {characters[0].__name__} (전사): 자네, 전사가 되거라.")
                print(f"2. {characters[1].__name__} (도적): 도적만큼 멋진 직업은 없다구! ")
                print(f"3. {characters[2].__name__} (법사): 마법의 힘을 보여주지.")

                while True:
                    try:                                              # 파이썬에서 에러를 표시하기 위한 함수
                        choice = int(input("번호 입력: "))              # 번호 입력 화면

                        if 1 <= choice <= len(characters):             # 만약 선택한 숫자가 1보다 크고 캐릭터의 갯수(3)보다 작거나 같은가?
                            player_class = characters[choice - 1]      # 플레이어의 캐릭터는 리스트 인덱스에서 선택(인덱스는 0부터 시작하므로 -1을 해야 가리킴)
                            self.name = input("캐릭터 이름을 입력하세요: ")
                            self.player = player_class(self.name)    # 고른 클래스를 self.player에 저장
                            break

                        else:
                            print("1~3 사이의 번호를 입력하세요.")         # 그 이외의 번호를 누를시에 예외처리

                    except ValueError:                                 # 숫자가 아닌 것을 입력할 시에 예외처리
                        print("숫자를 입력하세요.")

            else:                                                   # 다음라운드 시작시
                self.player.hp = min(                               # 플레이어의 체력은 
                self.player.max_hp,                                 # 플레이어의 최대 체력의
                self.player.hp + self.player.max_hp // 2            # 현재 체력 + 최대 체력의 절반을 더한 값
                )

            enemy_class = random.choice(characters)                 # 캐릭터에서 적은 랜덤으로 선택
            self.name = self.name
            self.other = enemy_class(self.name)

            while self.player.hp > 0 and self.other.hp > 0:         # 플레이어의 체력이 0이상이고 에너미의 체력이 0 이상일때
                self.display()                                      # 현재 상황 표시            
                self.player_action()                                # 플레이어 액션

                if self.other.hp <= 0:                              # 그 후 에너미의 체력이 0보다 같거나 작을시
                    break                                           # 해당 반복문 탈출

                time.sleep(2)                                       # 2초 일시 정지
                os.system("cls")                                    # 화면 클리어

                self.display()                                      # 해당 상황 표시
                self.enemy_action()                                 # 적 행동

                if self.player.hp <= 0:                             # 그 후 플레이어의 체력이 0보다 작거나 같을시
                    break                                           # 해당 반복문 탈출

                time.sleep(2)                                       # 2초 일시 정지
                os.system("cls")                                    # 화면 클리어

            self.display()                                          # 결과 상황 표시

            if self.player.hp <= 0:                                 # 플레이어 체력이 0보다 작거나 같을시
                print("플레이어가 패배했습니다. 게임 종료!")
                break                                               # 탈출

            else :                                                  # 승리했을시
                print(f"ROUND {self.round} 승리!")                   # 라운드[] 승리!

            choice = input("다음 라운드로 진행할까요? (y/n): ")         # 컨티뉴 여부

            if choice.lower() != "y":                               # 대문자 넣는 여부(y를 하면 진행, 아니면 다음줄 진행)
                print("게임을 종료합니다.")                            # 
                break

            self.round += 1                                         # 카운트 +1




game = Game()
game.run()
