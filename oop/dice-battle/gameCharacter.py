import random

class Character():



    def __init__(self, hp, max_hp, name, dice_num):
        self.hp = hp
        self.max_hp = max_hp
        self.name = name
        self.dice_num = dice_num
        self.roll_list = []

# 메소드

    # roll() : 1~6의 눈금을 가진 주사위를 dice_num개 만큼 굴리고, 그 값들을 리스트로 반환한다.
    def roll(self):
        self.roll_list = []
        for i in range(self.dice_num):
            self.roll_list.append(random.randint(1,6))

    # attack(other) : 주사위를 굴린 값의 합만큼 other 캐릭터에게 데미지를 준다.
    def attack(self, other):
        damage = 0
        for i in self.roll_list:
            damage += i
        other.hp -= damage

    # heal() : 주사위를 굴린 값의 합만큼 자신의 hp를 회복한다. 단, max_hp 이상으로 회복되지는 않는다.
    def heal(self):
        recovery = 0
        for i in self.roll_list:
            recovery+= i

        # 캐릭터의 max_hp 초과 회복 X
        if self.hp + recovery > self.max_hp:
            self.hp = self.max_hp
        else:
            self.hp += recovery



class Rogue(Character):
    # max_hp는 75으로 설정한다.
    # dice_num을 2개로 설정한다.
    def __init__(self, name):
        super().__init__(hp=75, max_hp=75, name=name, dice_num=2)


    def attack(self,other):

        self.roll()

        damage = 0
        # 현재 주사위 눈의 합 데미지 (두 눈이 '홀,홀', '짝,짝' 일 경우 사용)
        for i in self.roll_list:
            damage += i
        
        # 두 눈이 '홀,홀', '짝,짝' 일 경우
        if (self.roll_list[0] + self.roll_list[1]) % 2 == 0:
            self.roll()
            for i in self.roll_list:        
                damage += i
            other.hp -= damage
            print("럭키 세븐 발동!")
        # 두 눈이 '홀,홀', '짝,짝' 이 아닐 경우 (주사위 두 눈 중 높은 수 데미지)
        else:
            damage = max(self.roll_list[0],self.roll_list[1])
            other.hp -= damage

    def heal(self):

        self.roll()
        recovery = 0
        # 두 눈이 '홀,홀', '짝,짝' 일 경우
        if (self.roll_list[0] + self.roll_list[1]) % 2 == 0:
            if self.hp + 20 > self.max_hp:
                self.hp = self.max_hp
            else:
                self.hp += 20
            print("훔친 파워 엘릭서를 마십니다.")
            
        # 두 눈이 '홀,홀', '짝,짝' 이 아닐 경우      
        else:
            if self.hp + recovery > self.max_hp:
                self.hp = self.max_hp
            else:
                self.hp += recovery            

class Warrior(Character):

    #override 
    def __init__(self,name):
        super().__init__(hp = 100, max_hp=100, name=name, dice_num=2)


    #공격!!! 
    def attack(self, other):

        self.roll()

        #같은 눈 2개가 나온 경우 (치명타)
        if self.roll_list[0] == self.roll_list[1]:
            #눈 하나 * 4 데미지
            damage = self.roll_list[0] * 4
            print("치명타 발동! 세게 때립니다.")
        #그 외의 경우에는 두 주사위 합만큼 데미지        
        else:
            damage = sum(self.roll_list)

        other.hp -= damage

    #회복!!!
    def heal(self):

        self.roll()

        recovery = 0
        # 똑같은 눈금의 주사위를 굴리면, 50만큼 회복한다.
        if self.roll_list[0] == self.roll_list[1]:
            recovery = 50
            if self.hp + recovery >= self.max_hp:
                recovery = self.max_hp
            else :
                self.hp += recovery
            print("파워 엘릭서를 마십니다.")
        # 그렇지 않은 경우, 두 주사위의 합만큼 회복한다.
        else:
            recovery = sum(self.roll_list)
            if self.hp + recovery >= self.max_hp:
                recovery = self.max_hp
            else :
                self.hp += recovery


class Magician(Character):      
    #override 
    def __init__(self,name):
        super().__init__(hp = 50, max_hp=50, name=name, dice_num=3)

    def attack(self, other):

        self.roll()

        # 1. 6, 6, 6 -> 궁극의 마법! 1000 데미지
        if self.roll_list == [6, 6, 6]:
            damage = 1000
            print("6 ! 6 ! 6 ! 잭팟! 적에게 1000 데미지를 입힙니다.")

        # 2. 1, 1, 1 -> 마법 역류! 자신의 HP 0
        elif self.roll_list == [1, 1, 1]:
            self.hp = 0
            damage = 0
            print("특수 스킬 시전 실패로 플레이어가 죽습니다")

        # 3. 연속 수(1,2,3 / 2,3,4 / 3,4,5 / 4,5,6) -> 상급 마법 +45 데미지
        elif sorted(self.roll_list)[0] + 1 == sorted(self.roll_list)[1] and sorted(self.roll_list)[1] + 1 == sorted(self.roll_list)[2]:
            damage = 45
            print("상급 마법 시전 성공! 큰 데미지를 입힙니다.")

        # 4. 세 주사위의 홀짝이 모두 같은 경우 -> 광범위 마법! (합 x 2) 데미지
        elif self.roll_list[0] % 2 == self.roll_list[1] % 2 == self.roll_list[2] % 2:
            damage = sum(self.roll_list) * 2
            print("광범위 마법 시전! 상당한 데미지를 입힙니다.")

        # 5. 그 외에는 가장 큰 눈만큼 데미지
        else:
            damage = max(self.roll_list)

        # 상대 HP 감소
        other.hp -= damage
        return damage


    def heal(self):

        self.roll()

        #셋 다 같은 숫자라면, 체력을 모두 회복한다.
        if self.roll_list[0] == self.roll_list[1] == self.roll_list[2]:
            self.hp = self.max_hp
            print("잭팟! 체력을 모두 회복합니다.")
        #세 주사위가 모두 홀수 또는 짝수라면, 30만큼 회복한다. 
        elif self.roll_list[0] % 2 == self.roll_list[1] % 2 == self.roll_list[2] % 2:
            recovery = 30
            if self.hp + recovery >= self.max_hp:
                recovery = self.max_hp
            else :
                self.hp += recovery
            print("엘릭서를 마십니다. 체력을 30 회복합니다.")
        # 위 조합이 아닐 경우, 세 주사위의 합 만큼 회복한다.
        else : 
            recovery = max(self.roll_list)
            self.hp += recovery
