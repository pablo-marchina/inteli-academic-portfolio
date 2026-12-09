class TelaJogo extends Phaser.Scene {

    constructor() {
        super({ key: 'TelaJogo' });
    }

    // Carregando assets
    preload() {

        // Sprite sheet do jogador
        this.load.spritesheet('jogador', 'assets/jogador.png', {
            frameWidth: 120,
            frameHeight: 88
        });

        // Sprite sheet do inimigo
        this.load.spritesheet('inimigo', 'assets/inimigo.png', {
            frameWidth: 81,
            frameHeight: 71
        });

        // Sprite sheet da bala
        this.load.spritesheet('bala', 'assets/bala.png', {
            frameWidth: 12,
            frameHeight: 12
        });

        // spritesheets jogador
        this.load.spritesheet('jogador_idle', 'assets/jogador_idle.png', { frameWidth:128, frameHeight:128 });
        this.load.spritesheet('jogador_attack', 'assets/jogador_attack.png', { frameWidth:160, frameHeight:128 });
        this.load.spritesheet('jogador_hurt', 'assets/jogador_hurt.png', { frameWidth:128, frameHeight:128 });
        this.load.spritesheet('jogador_death', 'assets/jogador_death.png', { frameWidth:128, frameHeight:128 });
        this.load.spritesheet('jogador_jump', 'assets/jogador_jump.png', { frameWidth:128, frameHeight:128 });

        // spritesheets inimigo
        this.load.spritesheet('inimigo_idle', 'assets/inimigo_idle.png', { frameWidth:81, frameHeight:71 });
        this.load.spritesheet('inimigo_attack', 'assets/inimigo_attack.png', { frameWidth:81, frameHeight:71 });
        this.load.spritesheet('inimigo_hurt', 'assets/inimigo_hurt.png', { frameWidth:81, frameHeight:71 });
        this.load.spritesheet('inimigo_death', 'assets/inimigo_death.png', { frameWidth:81, frameHeight:71 });

        // Sprite sheet da explosão da bala
        this.load.spritesheet('explosao', 'assets/explosao.png', { frameWidth:12, frameHeight:12 });

        // Imagens paradas
        this.load.image('plataforma', 'assets/plataforma.png');
        this.load.image('bg', 'assets/bg.png');
    }

    // Criando a cena
    create() {

        // Animação do jogador andando
        this.anims.create({
            key: 'andar',
            frames: this.anims.generateFrameNumbers('jogador', { start: 0, end: 6 }),
            frameRate: 10,
            repeat: -1
        });

        // Animações do jogador
        this.anims.create({
            key:'jogador_idle',
            frames:this.anims.generateFrameNumbers('jogador_idle',{start:0,end:3}),
            frameRate:8,
            repeat:-1
        });

        this.anims.create({
            key:'jogador_attack',
            frames:this.anims.generateFrameNumbers('jogador_attack',{start:0,end:3}),
            frameRate:12
        });

        this.anims.create({
            key:'jogador_hurt',
            frames:this.anims.generateFrameNumbers('jogador_hurt',{start:0,end:1}),
            frameRate:10
        });

        this.anims.create({
            key:'jogador_death',
            frames:this.anims.generateFrameNumbers('jogador_death',{start:0,end:5}),
            frameRate:10
        });

        this.anims.create({
            key:'jogador_jump',
            frames:this.anims.generateFrameNumbers('jogador_jump',{start:0,end:5}),
            frameRate:10
        });

        // Animação do inimigo andando
        this.anims.create({
            key: 'inimigo_andar',
            frames: this.anims.generateFrameNumbers('inimigo', { start: 0, end: 3 }),
            frameRate: 8,
            repeat: -1
        });

        // Animações do inimigo
        this.anims.create({
            key:'inimigo_attack',
            frames:this.anims.generateFrameNumbers('inimigo_attack',{start:0,end:7}),
            frameRate:10
        });

        this.anims.create({
            key:'inimigo_hurt',
            frames:this.anims.generateFrameNumbers('inimigo_hurt',{start:0,end:3}),
            frameRate:10
        });

        this.anims.create({
            key:'inimigo_death',
            frames:this.anims.generateFrameNumbers('inimigo_death',{start:0,end:5}),
            frameRate:10
        });

        // Animação da explosão da bala
        this.anims.create({
            key:'explosao',
            frames:this.anims.generateFrameNumbers('explosao',{start:0,end:6}),
            frameRate:15
        });

        // Variáeis
        this.placar = 0; // sistema de pontuação
        this.vida = 3;           // vidas
        this.gameOver = false;   // aviso de fim de jogo

        // Fundo do jogo
        this.add.image(400, 300, 'bg').setDisplaySize(800, 600);

        // Plataformas
        this.plataformas = this.physics.add.staticGroup();

        // CHÃO
        let chao = this.plataformas.create(400, 580, 'plataforma')
            .setDisplaySize(800, 40)
            .refreshBody();

        chao.body.setSize(800, 20);

        // Plataformas no ar
        let bordas = [
            {x:150,y:440},
            {x:400,y:320},
            {x:650,y:460}
        ];

        bordas.forEach(B => {

            let plat = this.plataformas.create(B.x, B.y, 'plataforma')
                .setDisplaySize(350, 150)
                .refreshBody();

            plat.body.setSize(210, 35); // hitbox menor
        });

        // Jogador
        this.jogador = this.physics.add.sprite(400, 300, 'andar');
        this.jogador.setCollideWorldBounds(true);
        this.jogador.setBounce(0);
        this.jogador.setSize(60, 70);
        this.jogador.setOffset(30, 10);

        // Colisão do jogador com plataformas
        this.physics.add.collider(this.jogador, this.plataformas);

        //Controles
        this.cursors = this.input.keyboard.createCursorKeys();
        this.keyA = this.input.keyboard.addKey(Phaser.Input.Keyboard.KeyCodes.A);
        this.keyD = this.input.keyboard.addKey(Phaser.Input.Keyboard.KeyCodes.D);
        this.keyW = this.input.keyboard.addKey(Phaser.Input.Keyboard.KeyCodes.W);

        this.balas = this.physics.add.group();
        this.inimigos = this.physics.add.group();

        // Colisões
        this.physics.add.overlap(this.balas, this.inimigos, this.balaatingeinimigo, null, this);
        this.physics.add.collider(this.inimigos, this.jogador, this.inimigoatingejogador, null, this);
        // não farei isso para deixar mais difícil this.physics.add.collider(this.inimigos, this.plataformas);

        // Placar
        this.placarTexto = this.add.text(16,16,'Pontuação: 0', { fontSize:'20px', color:'#ffffff' });
        this.vidaTexto = this.add.text(16,42,'Vida: 3', { fontSize:'18px', color:'#ff4444' });

        // Tiro na direção do mouse
        this.input.on('pointerdown', function (pointer) {

            // Jogador faz animação de ataque
            this.jogador.anims.play('jogador_attack', true);

            let bala = this.balas.create(this.jogador.x, this.jogador.y, 'bala');

            if (bala) {

                bala.body.allowGravity = false;
                bala.setScale(1);

                // Move a bala na direção do clique
                this.physics.moveTo(bala, pointer.x, pointer.y, 500);

                // Destroi a bala após 3 segundos
                this.time.delayedCall(3000, function () {
                    if (bala && bala.active) bala.destroy();
                });
            }

        }, this);

        this.quantidadeSpawn = 1;

        // Spawn contínuo
        this.time.addEvent({
            delay: 1500, // spawn a cada 1.5 segundos
            loop: true,
            callback: () => {
                for(let i = 0; i < this.quantidadeSpawn; i++){
                    this.spawninimigo();
                }

            }
        });


        // Aumenta dificuldade ao longo do tempo
        this.time.addEvent({
            delay: 10000, // a cada 10 segundos
            loop: true,
            callback: () => {
                this.quantidadeSpawn += 1;
            }
        });
    }

    update() {

        let velocidade = 200;

        // Movimento esquerda
        if (this.cursors.left.isDown || this.keyA.isDown) {
            this.jogador.setVelocityX(-velocidade);
            this.jogador.setFlipX(true);
            this.jogador.anims.play('andar', true);
        } 
        // Movimento direita
        else if (this.cursors.right.isDown || this.keyD.isDown) {
            this.jogador.setVelocityX(velocidade);
            this.jogador.setFlipX(false);
            this.jogador.anims.play('andar', true);
        } 
        // Parado
        else {
            this.jogador.setVelocityX(0);
            this.jogador.anims.play('andar');
        }

        // Pulo somente se estiver no chão
        if ((this.cursors.up.isDown || this.keyW.isDown) && this.jogador.body.blocked.down) {
            this.jogador.setVelocityY(-350);
            this.jogador.anims.play('jogador_jump');
        }

        // Inimigos que seguem o jogador
        this.inimigos.children.iterate((inimigo) => {
            if (inimigo) {
                this.physics.moveToObject(inimigo, this.jogador, 120);
            }
        });

        // Verifica Game Over
        if (this.vida <= 0 && !this.gameOver) {
            this.gameOver = true;
            this.registry.set('finalScore', this.placar);
            this.time.delayedCall(400, () => {
                this.scene.start('TelaGameOver');
            });
        }
    }

    // Inimigor aparecer lugar alatório
    spawninimigo() {

        const lado = Phaser.Math.Between(0, 3);
        let x, y;

        // Define de qual lado ele nasce (aleatório)
        switch(lado) {
            case 0: x = Phaser.Math.Between(0, 800); y = -50; break;
            case 1: x = Phaser.Math.Between(0, 800); y = 650; break;
            case 2: x = -50; y = Phaser.Math.Between(0, 650); break;
            case 3: x = 850; y = Phaser.Math.Between(0, 650); break;
        }

        let inimigo = this.inimigos.create(x, y, 'inimigo');
        inimigo.setScale(1);

        // Ajuste da hitbox
        inimigo.body.setSize(70, 60);
        inimigo.setCollideWorldBounds(false);
        inimigo.anims.play('inimigo_andar', true);
    }

    // Acerta tiro
    balaatingeinimigo(bala, inimigo){

        bala.destroy();

        // Explosão da bala
        let boom = this.add.sprite(inimigo.x, inimigo.y, 'explosao');
        boom.play('explosao');

        boom.on('animationcomplete', () => {
            boom.destroy();
        });

        // Inimigo sofre dano
        if (inimigo && inimigo.active) {
            inimigo.anims.play('inimigo_hurt');
            }

        this.time.delayedCall(100, () => {

            // Inimigo morre
            if (inimigo && inimigo.active) {

                inimigo.anims.play('inimigo_death');


                this.time.delayedCall(100, () => {

                    if (inimigo && inimigo.active) {
                        inimigo.destroy();
                    }
        
                });
            }
        });

        this.placar += 10;
        this.placarTexto.setText('Pontuação: ' + this.placar);

    }

    // Colisão com o jogador
    inimigoatingejogador(jogador, inimigo){

        // Inimigo ataca
        inimigo.anims.play('inimigo_attack');

        this.vida -= 1;
        this.vidaTexto.setText('Vida: ' + this.vida);

        // Jogador sofre dano
        this.jogador.anims.play('jogador_hurt');

        inimigo.destroy();
        
        if(this.vida <= 0){

            // Jogador morre
            jogador.anims.play('jogador_death');

            this.time.delayedCall(600, () => {
                this.scene.start('TelaGameOver');
            });

        }

        this.time.delayedCall(300, () => {
            inimigo.destroy();
        })
    }
}