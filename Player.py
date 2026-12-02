from CollideObjectBase import SphereCollideObject
from panda3d.core import Loader, NodePath, Vec3, TransparencyAttrib, CollisionHandlerEvent, CollisionTraverser, CollisionHandlerPusher
from direct.task.Task import TaskManager
from typing import Callable
from direct.interval.LerpInterval import LerpFunc
from direct.particles.ParticleEffect import ParticleEffect
import re
from direct.task import Task
from direct.gui.OnscreenImage import OnscreenImage
from SpaceJamClasses import Missile, Laser, OrbXp
import random


class SpaceShip(SphereCollideObject):

     

    def __init__(self, loader: Loader, camera : NodePath, taskMgr: TaskManager, accept: Callable[[str, Callable], None],modelPath: str, parentNode: NodePath,
                  nodeName: str, texPath: str, posVec: Vec3, scaleVec: float):

        super(SpaceShip, self).__init__(loader, modelPath, parentNode, nodeName, Vec3(0, 0, 0), 1)

        self.render = parentNode
        self.camera = camera
        self.taskMgr = taskMgr
        self.accept = accept
        self.modelNode.setPos(posVec)
        self.modelNode.setScale(scaleVec)
        self.loader = loader

        self.modelNode.setName(nodeName)
        tex = loader.loadTexture(texPath)
        self.modelNode.setTexture(tex,1)

        self.camera.reparentTo(self.modelNode)
        self.camera.setPos(0, -40, 10)
        self.camera.lookAt(self.modelNode)

        self.setKeyBindings()
        self.weapons = {
            'missile': {
                'class': Missile,
                'ammo': 5,
                'maxAmmo': 5,
                'distance': 4000,
                'duration': 2.0,       # Lower = faster travel
                'model': './Assets/Phaser/phaser.egg',
                'scale': 4.0,
                'reloadTime': 2.0
            },
            'laser': {
                'class': Laser,
                'ammo': 20,
                'maxAmmo': 20,
                'distance': 6000,
                'duration': 0.5,       # Faster than missile
                'model': None,
                'scale': 2.0,
                'reloadTime': 1.0
            }
        }



        self.rate = 25
        # self.missileBay = 1
        self.cntExplode = 0
        self.explodeIntervals = {}
        self.playerXP = 0
        self.active_orbs = []
        self.traverser = CollisionTraverser()
        self.traverser.traverse(self.render)
        self.taskMgr.add(self.collisionLoop, "collisionTask")


        self.handler = CollisionHandlerEvent()
        self.handler.addInPattern('into')
        self.accept('into', self.HandleInto)
        self.taskMgr.add(self.CheckIntervals, 'checkMissiles', 34)
        self.EnableHUD()
        self.SetParticles()
        

        


        

    def collisionLoop(self, task):
        # This must be called every single frame manually
        self.traverser.traverse(self.render) 
        return task.cont

    def setKeyBindings(self):

        # self.comboKeys = {'f': 0, 'space': 0}
        # self.accept('f', self.ComboAction, ['f', 1])
        # self.accept('f-up', self.ComboAction, ['f', 0])
        # self.accept('space', self.ComboAction, ['space', 1])
        # self.accept('space-up', self.ComboAction, ['space', 0])


        self.accept('w', self.Thrust, [1])
        self.accept('w-up', self.Thrust, [0])
        # Heading/Yaw (Turning Left/Right)
        self.accept("a", self.Turn, [1, 1])       # Left (positive direction)
        self.accept("a-up", self.Turn, [1, 0])
        self.accept("d", self.Turn, [-1, 1])      # Right (negative direction)
        self.accept("d-up", self.Turn, [-1, 0])

        # Pitch (Pitching Up/Down)
        self.accept("arrow_up", self.Pitch, [1, 1])    # Nose Up
        self.accept("arrow_up-up", self.Pitch, [1, 0])
        self.accept("arrow_down", self.Pitch, [-1, 1])  # Nose Down
        self.accept("arrow_down-up", self.Pitch, [-1, 0])

        # Roll (Banking Left/Right)
        self.accept("q", self.Roll, [1, 1])       # Roll Left
        self.accept("q-up", self.Roll, [1, 0])
        self.accept("e", self.Roll, [-1, 1])      # Roll Right
        self.accept("e-up", self.Roll, [-1, 0])
        self.accept('f', self.Fire, ['missile'])
        self.accept('space', self.Fire, ['laser'])



    def Thrust(self, keyDown):
                if keyDown:
                        base.taskMgr.add(self.ApplyThrust, 'forward-thrust')

                else:
                        base.taskMgr.remove('forward-thrust')

    def ApplyThrust(self, task):
                

                trajectory = self.render.getRelativeVector(self.modelNode, Vec3.forward())
                trajectory.normalize()

                self.modelNode.setFluidPos(self.modelNode.getPos() + trajectory * self.rate)

                return task.cont


    # YAW LEFT / RIGHT (Z-Axis Rotation)
    def Turn(self, direction, keyDown):
        # direction: 1 for left, -1 for right
        task_name = 'turn-task'
        if keyDown:
            base.taskMgr.add(self.ApplyTurn, task_name, extraArgs=[direction], appendTask=True)
        else:
            base.taskMgr.remove(task_name)

    def ApplyTurn(self, direction, task):
        rate = 2
        # Modifying H (Heading/Yaw) steers the ship left or right
        self.modelNode.setH(self.modelNode.getH() + (rate * direction))
        return task.cont



    # --- PITCH UP / DOWN (X-Axis Rotation) ---
    def Pitch(self, direction, keyDown):
        # direction: 1 for up, -1 for down
        task_name = 'pitch-task'
        if keyDown:
            base.taskMgr.add(self.ApplyPitch, task_name, extraArgs=[direction], appendTask=True)
        else:
            base.taskMgr.remove(task_name)

    def ApplyPitch(self, direction, task):
        rate = 2
        # Modifying P (Pitch) tilts the ship nose up or down
        self.modelNode.setP(self.modelNode.getP() + (rate * direction))
        return task.cont


    #  ROLL LEFT / RIGHT (Y-Axis Rotation) 
    def Roll(self, direction, keyDown):
        # direction: 1 for roll left, -1 for roll right
        task_name = 'roll-task'
        if keyDown:
            base.taskMgr.add(self.ApplyRoll, task_name, extraArgs=[direction], appendTask=True)
        else:
            base.taskMgr.remove(task_name)

    def ApplyRoll(self, direction, task):
        rate = 2
        self.modelNode.setR(self.modelNode.getR() + (rate * direction))
        return task.cont
    

    # def ComboAction(self, key, keyDown):
    #     self.comboKeys[key] = keyDown
    #     task_name = 'f-space-combo-task'

    #     # Start task only when BOTH keys are held down (and task isn't already running)
    #     if self.comboKeys['f'] and self.comboKeys['space']:
    #         if not base.taskMgr.hasTaskNamed(task_name):
    #             base.taskMgr.add(self.ApplyComboAction, task_name)
    #     elif self.comboKeys['f'] and not self.comboKeys['space']:
             
    #     else:
    #         base.taskMgr.remove(task_name)

    # def ApplyComboAction(self, task):
    #     # Put whatever should happen continuously while F + Space are held here
    #     print("F and Space held down!")

    #     return task.cont
         
    
    def Fire(self, weaponType = 'missile'):

         weapon = self.weapons[weaponType]

         if weapon['ammo'] > 0:
                aim = self.render.getRelativeVector(self.modelNode, Vec3.forward())
                aim.normalize()
                fireSolution = aim * weapon['distance']
                inFront = aim * 150
                posVec = self.modelNode.getPos() + inFront
                travVec = fireSolution + self.modelNode.getPos()
                weapon['ammo'] -= 1
                # tag = 'Missile' + str(Missile.missileCount)

                ProjectileClass = weapon['class']
                # ProjectileClass.count += 1  # Give both Missile and Laser a shared `.count` attribute
                tag = f"{weaponType}_{ProjectileClass.count}"

                projectile = ProjectileClass(
                    self.loader, weapon['model'], self.render, tag, posVec, weapon['scale']
                )
                projectile.modelNode.lookAt(travVec)

                # Use weapon['duration'] to control speed
                ProjectileClass.Intervals[tag] = projectile.modelNode.posInterval(
                    weapon['duration'], travVec, startPos=posVec, fluid=1
                )
                ProjectileClass.Intervals[tag].start()

                self.traverser.addCollider(projectile.collisionNode, self.handler)
                self.traverser.showCollisions(self.render)



         else:
                taskName = f"reload_{weaponType}"
                if not self.taskMgr.hasTaskNamed(taskName):
                    # print(f"Initializing {weaponType} reload...")
                    self.taskMgr.doMethodLater(
                        weapon['reloadTime'], self.Reload, taskName, extraArgs=[weaponType], appendTask=True
                    )

    def Reload(self, weaponType, task):
        weapon = self.weapons[weaponType]
        weapon['ammo'] = weapon['maxAmmo']
        # print(f"{weaponType.capitalize()} reloaded!")
        return Task.done
    def CheckIntervals(self, task):
    # Loop over every weapon class defined in self.weapons
        for weapon in self.weapons.values():
            ProjectileClass = weapon['class']

            # Iterate over a list copy of keys so deleting items never causes a RuntimeError
            for tag in list(ProjectileClass.Intervals.keys()):
                if not ProjectileClass.Intervals[tag].isPlaying():
                    ProjectileClass.cNodes[tag].detachNode()
                    ProjectileClass.fireModels[tag].detachNode()

                    del ProjectileClass.Intervals[tag]
                    del ProjectileClass.fireModels[tag]
                    self.traverser.removeCollider(ProjectileClass.cNodes[tag])
                    del ProjectileClass.cNodes[tag]
                    del ProjectileClass.collisionSolids[tag]

                    # print(f"{tag} has reached the end of its fire solution")

        return task.cont


    def EnableHUD(self):
         self.Hud = OnscreenImage(image = './Assets/Hud/Reticle3b.png', pos= Vec3(0, 0, 0), scale = 0.1)
         self.Hud.setTransparency(TransparencyAttrib.MAlpha)

    def HandleInto(self, entry):
        fromNode = entry.getFromNodePath().getName()
        # print("fromNode: " + fromNode)
        intoNode = entry.getIntoNodePath().getName()
        # print("intoNode: " + intoNode)
        intoPosition = Vec3(entry.getSurfacePoint(self.render))
        tempVar = fromNode.split('_')
        # print("tempVar: " + str(tempVar))
        shooter = tempVar[0]
        # print("Shooter: " + str(shooter))
        tempVar = intoNode.split('_')
        # print("TempVar1: " + str(tempVar))
        tempVar = intoNode.split('_')
        # print("TempVar2: " + str(tempVar))
        victim = tempVar[0]
        # print("Victim: " + str(victim))
        pattern = r'[0-9]'
        strippedString = re.sub(pattern, '', victim)
        # print(strippedString)
        if (strippedString == "Drone"  or strippedString == 'Space Station'):
            #  print(victim, ' hit at ', intoPosition)
             self.DestroyObject(victim, intoPosition)
        elif(strippedString == "Planet"):
             into_np = entry.getIntoNodePath()
             planet_node = into_np.getNetPythonTag('owner')
             if planet_node.hp > 0:
                self.DamageObject(into_np, shooter)
             else:
                self.DestroyObject(victim, intoPosition)
        elif(strippedString =="PowerUp"):
             self.RandomPowerUp()

        # print(shooter + 'is DONE.')
        for weapon in self.weapons.values():
            ProjectileClass = weapon['class']
            if shooter in ProjectileClass.Intervals:
                ProjectileClass.Intervals[shooter].finish()
                break


    def RandomPowerUp(self):
         if random.randint(1, 100) % 2 == 0:
              self.rate *= 10
            #   print("Speed increased!")
         else:
              self.missileDistance /= 2
            #   print("Missile slows down")

    def DamageObject(self, nodePath,  projectile):
        #  nodeID = self.render.find("**/" + projectile)
        #  nodeID.detachNode()
         owner = nodePath.getNetPythonTag('owner')
         if owner is not None:
              if projectile == 'laser':

                owner.take_damage(100)
              else: 
                owner.take_damage(500)

              


    def DestroyObject(self, hitID, hitPosition):
         
         
         searchStr = hitID if "**/" in hitID else f"**/{hitID}"
         nodeID = self.render.find(searchStr)

         if not nodeID.isEmpty():
                worldPos = nodeID.getPos(self.render)


                if hitID.startswith("Drone"):
                    self.explodeEffect.setScale(20)
                    self.SpawnXP(worldPos, count = 1)

                else:
                    self.explodeEffect.setScale(200)
                    self.SpawnXP(worldPos, count = 20)

                self.explodeNode.setPos(hitPosition)
                self.Explode()
                nodeID.detachNode()


    def SpawnXP(self, centerPos, count=5):
        for _ in range(count):
            # Scatter orbs slightly around the destroyed planet's position
            offset = Vec3(
                random.uniform(-150, 150),
                random.uniform(-150, 150),
                random.uniform(-150, 150)
            )
            # Reuse a small sphere/drone model or a custom orb model
            orb = OrbXp(self.loader, "./Assets/Planets/protoPlanet.x", self.render,"XPOrb",
                "./Assets/Player/sphere1_auv.jpg",
                centerPos + offset, 15, xpValue=50)
            self.active_orbs.append(orb)

    def CollectXP(self, entry):
        print("XP collected!")
        # Grab the NodePath of the orb that was hit
        orbModelNP = entry.getIntoNodePath().getParent()

        if not orbModelNP.isEmpty():
            xp = orbModelNP.getPythonTag("xp_value") or 10
            self.playerXP += xp
            print(f"Collected {xp} XP! Total XP: {self.playerXP}")
            
            # Remove the collected orb from the scene
            orbModelNP.removeNode()



    def Explode(self):
         self.cntExplode += 1
         tag = 'particles-' + str(self.cntExplode)
         # Reset and start immediately so it never misses t == 0
         self.explodeEffect.disable()
         self.explodeEffect.start(self.explodeNode, self.render)

         self.explodeIntervals[tag] = LerpFunc(self.ExplodeLight, duration = 4.0)
         self.explodeIntervals[tag].start()


    def ExplodeLight(self, t):
         if t >= 1.0 and self.explodeEffect:
              self.explodeEffect.disable()

       

    def SetParticles(self):
         base.enableParticles()
         self.explodeEffect = ParticleEffect()
         self.explodeEffect.loadConfig("./Assets/ParticleEffects/basic_xpld_efx.ptf")
         self.explodeNode = self.render.attachNewNode('ExplosionEffects')


            

          




