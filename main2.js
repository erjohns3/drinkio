function visibility() {
    if (document.hidden) {
        let visibility = {
            uuid: uuid,
            type: "hidden"
        };
        socket.send(JSON.stringify(visibility));
        console.log("hidden");
    }else{
        if (socket.readyState == WebSocket.CLOSED) {
            socketInit();
        }
        let visibility = {
            uuid: uuid,
            type: "visible"
        };
        socket.send(JSON.stringify(visibility));
        console.log("visible");
    }
}

function socketInit() {
    console.log("socket init");

    socket = new WebSocket("wss://" + location.hostname + ":8765");
    console.log("wss://" + location.hostname + ":8765");

    socket.onopen = function () {
        console.log("socket open");

        let query = {
            uuid: uuid,
            type: "query",
            agent: navigator.userAgent
        };
        socket.send(JSON.stringify(query));

        document.onvisibilitychange = visibility;
        visibility();

        if (!socketConnected) {
            socketConnected = true;
            statusConnection.textContent = "Connected";
            statusConnection.style.color = "var(--color-pos)";
        }
    }

    socket.onclose = function () {
        console.log("socket close");
        if (socketConnected) {
            socketConnected = false;
            statusConnection.textContent = "Disconnected";
            statusConnection.style.color = "var(--color-neg)";
        }
        let delay = 3000;
        if (socketAttempts == 0) {
            delay = 0;
        }
        setTimeout(() => {
            if (socket.readyState == WebSocket.CLOSED) {
                socketInit();
            }
        }, delay);
        
        socketAttempts++;
    }

    socket.onerror = function (event) {
        console.log("socket error", event);
        socket.close();
    }

    socket.onmessage = function (event) {
        console.log("socket message");
        let msg = JSON.parse(event.data);
        console.log(msg);
        if (msg.type == 'config') {
            socketAttempts = 0;

            drinks = msg.drinks;
            ingredients = msg.ingredients;

            for (let name in drinks) {
                if (drinkElems[name] == null) {

                    drinkElems[name] = new DrinkItem(name, 'drinks');
                    lists['drinks'].append(drinkElems[name]);
                }

                drinkElems[name].updateEmpty();
            }

            for (let name in ingredients) {
                if (ingredientElems[name] == null) {

                    ingredientElems[name] = new IngredientItem(name);
                    lists['ingredients'].append(ingredientElems[name]);
                }

                ingredientElems[name].updateEmpty();
                ingredientElems[name].updateSquare();

                if(ingredientInfoName.textContent == name){
                    setIngredientInfoEmpty(ingredients[name].empty);
                }
            }

            drinkElems['__custom__'].updateEmpty();

            if (detailElems['drinks'].expanded) {
                detailElems['drinks'].updateEmpty();
            }
            if (detailElems['ingredients'].expanded) {
                detailElems['ingredients'].updateEmpty();
            }
        }

        if (msg.type == 'status') {
            let position = -1;
            for(let i=0; i<msg.queue.length; i++){
                if(msg.queue[i] == uuid){
                    position = i;
                    break;
                }
            }
            console.log(position);

            if (position != queuePosition || msg.state != makerState) {
                queuePosition = position;
                makerState = msg.state;
                statusState.textContent = makerState;

                if(queuePosition == 0 && (makerState == "CANCELLING" || makerState == "FINISHED")){
                    orderState = 4;
                }else if(queuePosition == 0 && makerState == "POURING"){
                    orderState = 3;
                }else if(queuePosition == 0){
                    orderState = 2;
                }else if(queuePosition > 0){
                    orderState = 1;
                }else{
                    orderState = 0;
                }

                if (detailElems['drinks'].expanded) {
                    detailElems['drinks'].updateButtons();
                }
                if (detailElems['ingredients'].expanded) {
                    detailElems['ingredients'].updateButtons();
                }
                
                if (orderState == 2) {
                    statusButton.classList.remove("gray", "cancel");
                    statusButton.classList.add("pour");
                    statusButton.textContent = "Pour";
                } else if (orderState == 3) {
                    statusButton.classList.remove("gray", "pour");
                    statusButton.classList.add("cancel");
                    statusButton.textContent = "Cancel";
                } else {
                    statusButton.classList.remove("cancel", "pour");
                    statusButton.classList.add("gray");
                    statusButton.textContent = "Pour";
                }
            }
            
            if (makerState == "QUEUED") {
                statusBaseAnimation.cancel();
                let keyframes = new KeyframeEffect(
                    statusBase,
                    [
                        { transform: "scaleX(100%)" },
                        { transform: "scaleX(0%)" },
                    ],
                    {
                        duration: 1000 * msg.total, 
                        delay: -1000 * msg.progress,
                    }
                );
                  
                statusBaseAnimation = new Animation(keyframes);
                statusBaseAnimation.play();
                
                statusBase.classList.remove("bar-pour", "bar-clean");
                statusBase.classList.add("bar-queued");
            }
            else if (makerState == "POURING") {
                statusBaseAnimation.cancel();
                let keyframes = new KeyframeEffect(
                    statusBase,
                    [
                        { transform: "scaleX(0%)" },
                        { transform: "scaleX(100%)" },
                    ],
                    {
                        duration: 1000 * msg.total, 
                        delay: -1000 * msg.progress,
                    }
                );
                  
                statusBaseAnimation = new Animation(keyframes);
                // statusBaseAnimation.play();
                
                statusBase.classList.remove("bar-queued", "bar-clean");
                // statusBase.classList.add("bar-pour");
            }
            else if (makerState == "CLEANING") {
                statusBaseAnimation.cancel();
                let keyframes = new KeyframeEffect(
                    statusBase,
                    [
                        { transform: "scaleX(0%)" },
                        { transform: "scaleX(100%)" },
                    ],
                    {
                        duration: 1000 * msg.total, 
                        delay: -1000 * msg.progress,
                    }
                );
                
                statusBaseAnimation = new Animation(keyframes);
                // statusBaseAnimation.play();
                
                statusBase.classList.remove("bar-queued", "bar-pour");
                // statusBase.classList.add("bar-clean");
            }
            else {
                statusBase.classList.remove("bar-pour", "bar-queued", "bar-clean");
            }

            if (orderState >= 1) {
                statusQueue.textContent = "Queue: " + (queuePosition+1) + "/" + msg.queue.length;
                statusDrink.textContent = queuedDrink.name;
                statusOutlet.textContent = '';//queuedDrink.outlet;
            } else {
                statusQueue.textContent = "Queue: " + msg.queue.length;
                statusDrink.textContent = "";
                statusOutlet.textContent = "";
            }
        }

        if (msg.type == 'user') {
            userDrinks.textContent = decimal(msg.drinks, 1);
            userBAC.textContent = decimal(msg.bac, 3);

            userNameInput.value = msg.name;
            userWeightInput.valueAsNumber = msg.weight;

            if(msg.admin && !admin){
                admin = true;
                userAdmin.style.visibility = 'visible';
            }

            if (msg.name != "" && drinkElems['__custom__'].nameElem.textContent == "Custom Drink") {
                drinkElems['__custom__'].nameElem.textContent = msg.name + "'s Drink";
            }


            userSex = msg.sex;
            if (userSex == "male") {
                userFemaleButton.classList.remove("active");
                userMaleButton.classList.add("active");
            } else if (userSex == "female") {
                userMaleButton.classList.remove("active");
                userFemaleButton.classList.add("active");
            }
        }
    };
}

class DrinkItem extends HTMLElement {
    constructor(name, page) {
        super();

        this.appendChild(templateDrinkItem.content.cloneNode(true));

        this.name = name;
        if (drinks[this.name] != null) {
            this.ingredients = drinks[this.name];
        } else {
            this.ingredients = {};
        }

        this.empty = false;
        this.page = page;
        this.carbonation = 0;

        this.nameElem = this.querySelector(".drink-name");
        this.nameElem.textContent = this.name;

        this.ingredientsElem = this.querySelector(".ingredient-summary");
        this.ingredientsSummary = "";

        this.updateIngredients();

        this.onclick = function () {
            event.stopPropagation();
            this.expandDetail();
        };
    }

    updateEmpty() {
        let empty = false;
        let volume = 0;
        for (let ingredient in this.ingredients) {
            volume += this.ingredients[ingredient];
            if (ingredients[ingredient].empty) {
                empty = true;
                break;
            }
        }
        if (volume == 0) {
            empty = true;
        }

        if (empty && !this.empty) {
            this.classList.add("drink-empty");
            this.empty = empty;
        } else if (!empty && this.empty) {
            this.classList.remove("drink-empty");
            this.empty = empty;
        }
    }

    updateIngredients() {
        let volume = 0;
        let co2 = 0;
        const ingredientSummary = Object.keys(this.ingredients).join(', ');

        for (let ingredient in this.ingredients) {
            volume += this.ingredients[ingredient];
            co2 += ingredients[ingredient].carbonation * this.ingredients[ingredient];
        }
        if(volume != 0){
            this.carbonation = co2 / volume;
        }else{
            this.carbonation = 0;
        }

        if (ingredientSummary != this.ingredientSummary) {
            this.ingredientSummary = ingredientSummary
            this.ingredientsElem.textContent = this.ingredientSummary;
        }
    }

    expandDetail() {
        detailElems[this.page].name = this.name;

        detailElems[this.page].alcoholSlider.valueAsNumber = 1;
        detailElems[this.page].nonalcoholSlider.valueAsNumber = 1;
        detailElems[this.page].carbonationSlider.valueAsNumber = Math.round(this.carbonation * 10) * 10;
        detailElems[this.page].updateBody();
        detailElems[this.page].updateEmpty();

        detailElems[this.page].nameElem.value = this.nameElem.textContent;
        detailElems[this.page].ingredientBoxElem.style.height = (3.5 * Object.keys(this.ingredients).length) + "vh";

        if (detailElems[this.page].expanded) {
            return;
        }
        detailElems[this.page].expanded = true;

        detailElems[this.page].bodyElem.classList.remove("shrunk");

        let y = -this.getBoundingClientRect().top + pages[this.page].getBoundingClientRect().top + bigVH;

        pages[this.page].classList.add("noscroll");
        lists[this.page].classList.add("notouch", "transparent");
        this.classList.add("notouch", "transparent");

        detailElems[this.page].style.top = this.offsetTop - bigVH + "px";
        detailElems[this.page].classList.remove("notouch", "transparent");
        detailElems[this.page].style.transform = "translateY(" + y + "px)";
    }
}
customElements.define('drink-item', DrinkItem);


class DrinkDetail extends HTMLElement {
    constructor() {
        super();

        var templateDrinkDetail = document.getElementById("template-drink-detail").content;
        this.appendChild(templateDrinkDetail.cloneNode(true));

        this.name = "";
        this.expanded = false;
        this.empty = false;
        this.same = false;
        this.carbonation = 0;

        this.page = this.getAttribute('page');
        
        this.nameElem = this.querySelector('.drink-name');
        this.itemElem = this.querySelector('.drink-header');

        this.bodyElem = this.querySelector('.drink-detail-body');
        this.ingredientBoxElem = this.querySelector('.ingredient-box');

        this.ingredients = {};
        this.ingredientsElem = new Array(40);
        var templateIngredientAmount = document.getElementById("template-ingredient-amount").content;
        for (var i = 0; i < 40; i++) {
            let item = templateIngredientAmount.cloneNode(true).children[0];
            this.ingredientsElem[i] = item;
            this.ingredientBoxElem.append(item);
        }
        console.log(this.page);
        if(this.page == "drinks"){
            this.customButton = this.querySelector('.custom-button');
            this.customButton.style.visibility = 'visible';
            this.customButton.onclick = () => {
                event.stopPropagation();
                for (let ingredient in drinkElems['__custom__'].ingredients) {
                    ingredientElems[ingredient].ingredientChange(0);
                }
                for (let ingredient in drinkElems[this.name].ingredients) {
                    ingredientElems[ingredient].ingredientChange(this.ingredients[ingredient]);
                }
                drinkElems['__custom__'].expandDetail()
                setPage('ingredients');
            }
        }else{
            this.clearButton = this.querySelector('.clear-button');
            this.saveButton = this.querySelector('.save-button');
            this.clearButton.style.visibility = 'visible';
            this.saveButton.style.visibility = 'visible';
            this.clearButton.onclick = () => {
                event.stopPropagation();
                for (let ingredient in drinkElems['__custom__'].ingredients) {
                    ingredientElems[ingredient].ingredientChange(0);
                }
                drinkElems['__custom__'].expandDetail()
            }
            this.saveButton.onclick = () => {
                event.stopPropagation();
                if (this.empty) {
                    return;
                }
                this.saveDrink();
            }

            this.nameElem.onclick = (event)=>{
                event.stopPropagation();
            };

            this.nameElem.classList.add('drink-name-input');

            this.nameElem.readOnly = false;
        }

        this.volume = this.querySelector('.volume-label');
        this.drinks = this.querySelector('.drinks-label');
        this.abv = this.querySelector('.abv-label');

        this.alcoholLabel = this.querySelector('.alcohol-label');
        this.alcoholSlider = this.querySelector('.alcohol-slider');
        this.alcoholSlider.oninput = this.updateBody.bind(this);
        this.alcoholSlider.addEventListener('touchstart', this.sliderStart, { passive: true });
        this.alcoholSlider.addEventListener('touchend', this.sliderStop, { passive: true });
        this.alcoholSlider.addEventListener('touchcancel', this.sliderStop, { passive: true });

        this.nonalcoholLabel = this.querySelector('.nonalcohol-label');
        this.nonalcoholSlider = this.querySelector('.nonalcohol-slider');
        this.nonalcoholSlider.oninput = this.updateBody.bind(this);
        this.nonalcoholSlider.addEventListener('touchstart', this.sliderStart, { passive: true });
        this.nonalcoholSlider.addEventListener('touchend', this.sliderStop, { passive: true });
        this.nonalcoholSlider.addEventListener('touchcancel', this.sliderStop, { passive: true });

        this.carbonationLabel = this.querySelector('.carbonation-label');
        this.carbonationSlider = this.querySelector('.carbonation-slider');
        this.carbonationSlider.oninput = this.updateBody.bind(this);
        this.carbonationSlider.addEventListener('touchstart', this.sliderStart, { passive: true });
        this.carbonationSlider.addEventListener('touchend', this.sliderStop, { passive: true });
        this.carbonationSlider.addEventListener('touchcancel', this.sliderStop, { passive: true });

        this.tubButton = this.querySelector('.tub-button');
        this.basementButton = this.querySelector('.basement-button');

        this.volumeLimit = false;

        this.tubButton.onclick = () => {
            event.stopPropagation();
            // this.detailClick('hottub');
        }
        this.basementButton.onclick = () => {
            this.detailClick('basement');
        }

        this.onclick = () => {
            event.stopPropagation();
            this.collapseDetail();
        };
    }

    sliderStart() {
        pageView.classList.add('noscroll');
    }

    sliderStop() {
        pageView.classList.remove('noscroll');
    }
 
    saveDrink() {
        let msg = {
            uuid: uuid,
            type: "save",
            name: this.nameElem.value,
            ingredients: this.ingredients,
        };
        socket.send(JSON.stringify(msg));
    }

    addQueue() {
        let msg = {
            uuid: uuid,
            type: "queue"
        };
        socket.send(JSON.stringify(msg));
    }

    removeQueue() {
        let msg = {
            uuid: uuid,
            type: "remove"
        };
        socket.send(JSON.stringify(msg));
    }

    changeQueue(outlet) {
        queuedDrink.name = this.nameElem.value;
        queuedDrink.ingredients = {};
        for (let ingredient in this.ingredients) {
            queuedDrink.ingredients[ingredient] = this.ingredients[ingredient];
        }
        queuedDrink.carbonation = this.carbonation;
        queuedDrink.outlet = outlet;
        if (orderState >= 1) {
            statusDrink.textContent = queuedDrink.name;
            statusOutlet.textContent = '';//queuedDrink.outlet;
        }
        this.same = true;
    }

    updateBody() {
        this.updateInfo();
        this.updateButtons();
    }

    updateInfo() {
        let alcoholMult = this.alcoholSlider.valueAsNumber;
        let nonalcoholMult = this.nonalcoholSlider.valueAsNumber;
        this.carbonation = this.carbonationSlider.valueAsNumber;
        let totalVolume = 0;
        let alcoholVolume = 0;
        this.same = true;
        if (this.nameElem.value != queuedDrink.name) {
            this.same = false;
        }
        if(this.carbonation != queuedDrink.carbonation){
            this.same = false;
        }
        let i = 0;
        this.ingredients = {};
        for (let ingredient in drinkElems[this.name].ingredients) {
            let abv = ingredients[ingredient].abv;
            let volume = 0;
            if (abv > 0) {
                volume = drinkElems[this.name].ingredients[ingredient] * alcoholMult;
                alcoholVolume += volume * abv;
            } else {
                volume = drinkElems[this.name].ingredients[ingredient] * nonalcoholMult;
            }
            this.ingredients[ingredient] = volume;
            if (this.ingredients[ingredient] != queuedDrink.ingredients[ingredient]) {
                this.same = false;
            }
            totalVolume += volume;
            if (ingredients[ingredient].empty) {
                this.ingredientsElem[i].textContent = ingredient + ": " + decimal(volume, 2) + " oz (EMPTY)";
            } else {
                this.ingredientsElem[i].textContent = ingredient + ": " + decimal(volume, 2) + " oz";
            }
            i++;
        }

        this.volume.textContent = "total: " + decimal(totalVolume, 2) + " oz";
        if(totalVolume >= 7.5){
            this.volumeLimit = true;
            this.volume.style.color = 'red';
            this.volume.style.fontWeight = 'bold';
        }else{
            this.volumeLimit = false;
            this.volume.style.color = 'white';
            this.volume.style.fontWeight = 'normal';
        }
        this.drinks.textContent = "drinks: " + decimal(alcoholVolume / 0.6, 1);
        if (totalVolume > 0) {
            this.abv.textContent = "ABV: " + decimal(alcoholVolume * 100 / totalVolume, 1) + "%";
        } else {
            this.abv.textContent = "ABV: 0%";
        }

        this.alcoholLabel.textContent = "Alcohol: " + alcoholMult + "x";
        this.nonalcoholLabel.textContent = "Non-alcohol: " + nonalcoholMult + "x";
        this.carbonationLabel.textContent = "Carbonation: " + this.carbonation + "%";
    }

    updateButtons() {
        if (orderState == 0) {
            this.basementButton.textContent = "Add Queue";
            this.tubButton.textContent = "Add Hot Tub";
        } else {
            if (this.same && queuedDrink.outlet == 'basement') {
                this.basementButton.textContent = "Remove Queue";
                this.tubButton.textContent = "Change Hot Tub";
            } else if (this.same && queuedDrink.outlet == 'hottub') {
                this.basementButton.textContent = "Change Queue";
                this.tubButton.textContent = "Remove Hot Tub";
            } else {
                this.basementButton.textContent = "Change Queue";
                this.tubButton.textContent = "Change Hot Tub";
            }
        }

        if (orderState >= 3 || this.volumeLimit) {
            this.basementButton.classList.add("gray");
            this.tubButton.classList.add("gray");
        }else{
            this.basementButton.classList.remove("gray");
            this.tubButton.classList.remove("gray");
        }
    }

    detailClick(outlet) {
        event.stopPropagation();
        if (this.empty) {
            return;
        }
        if(!this.volumeLimit){
            if (orderState == 0) {
                this.changeQueue(outlet);
                this.addQueue();
            }
            else if (orderState == 1 || orderState == 2) {
                if (this.same && queuedDrink.outlet == outlet) {
                    this.removeQueue();
                } else {
                    this.changeQueue(outlet);
                    this.updateButtons();
                }
            }
        }
    }

    collapseDetail() {
        let name = this.name;

        this.style.transform = "translateY(0px)";
        this.classList.add("notouch");
        this.bodyElem.classList.add("shrunk");

        pages[this.page].classList.remove("noscroll");
        lists[this.page].classList.remove("notouch", "transparent");

        setTimeout(() => {
            if(this.page != "drinks"){
                drinkElems[name].nameElem.textContent = this.nameElem.value;
            }
            drinkElems[name].classList.remove("notouch", "transparent");
            this.classList.add("transparent");
            this.style.top = "0px";
            this.expanded = false;
        }, 200);
    }

    updateEmpty() {
        if (drinkElems[this.name].empty && !this.empty) {
            this.classList.add("drink-empty");
            this.empty = drinkElems[this.name].empty;
        } else if (!drinkElems[this.name].empty && this.empty) {
            this.classList.remove("drink-empty");
            this.empty = drinkElems[this.name].empty;
        }
    }
}
customElements.define('drink-detail', DrinkDetail);


class IngredientItem extends HTMLElement {
    constructor(name) {
        super();

        this.appendChild(templateIngredientItem.content.cloneNode(true));

        this.name = name;
        this.empty = false;
        this.volume = 0;
        this.abv = ingredients[name].abv;

        this.nameElem = this.querySelector(".ingredient-name");
        this.nameElem.textContent = this.name;
        this.nameElem.onclick = this.editInfo.bind(this);

        this.plus = this.querySelector(".ingredient-plus");
        this.minus = this.querySelector(".ingredient-minus");

        this.volumeElem = this.querySelector(".ingredient-volume-input");
        this.volumeElem.valueAsNumber = 0;
        this.volumeElem.onblur = this.ingredientInput.bind(this);

        this.plus.onclick = this.ingredientPlus.bind(this);
        this.minus.onclick = this.ingredientMinus.bind(this);

        this.squareElem = this.querySelector(".ingredient-port");
        this.squareElem.textContent = ingredients[name].square;
        this.querySelector(".ingredient-abv").textContent = "ABV: " + decimal(this.abv*100, 0) + "%";

        // this.plus.addEventListener('touchstart', ()=>{
        //     this.ingredientPlus();
        //     clearInterval(this.buttonInterval);
        //     this.buttonInterval = setInterval(()=>{
        //         this.ingredientPlus();
        //     }, 100);
        // }, { passive: true });
        // this.plus.addEventListener('touchend', ()=>{
        //     clearInterval(this.buttonInterval);
        // }, { passive: true });
        // this.plus.addEventListener('touchcancel', ()=>{
        //     clearInterval(this.buttonInterval);
        // }, { passive: true });

        // this.minus.addEventListener('touchstart', ()=>{
        //     this.ingredientMinus();
        //     clearInterval(this.buttonInterval);
        //     this.buttonInterval = setInterval(()=>{
        //         this.ingredientMinus();
        //     }, 100);
        // }, { passive: true });
        // this.minus.addEventListener('touchend', ()=>{
        //     clearInterval(this.buttonInterval);
        // }, { passive: true });
        // this.minus.addEventListener('touchcancel', ()=>{
        //     clearInterval(this.buttonInterval);
        // }, { passive: true });

        // this.buttonInterval = null;
    }

    editInfo(){
        if(admin){
            ingredientInfoName.textContent = this.name;
            ingredientInfoSquare.value = this.squareElem.textContent;
            setIngredientInfoEmpty(this.empty);

            ingredientInfo.classList.remove("notouch", "transparent");
            lists['ingredients'].classList.add("notouch", "transparent");
            drinkElems['__custom__'].classList.add("notouch", "transparent");
        }
    }

    updateEmpty() {
        if (ingredients[this.name].empty && !this.empty) {
            this.classList.add("drink-empty");
            this.empty = ingredients[this.name].empty;
        } else if (!ingredients[this.name].empty && this.empty) {
            this.classList.remove("drink-empty");
            this.empty = ingredients[this.name].empty;
        }
    }

    updateSquare() {
        if (ingredients[this.name].square != this.squareElem.textContent) {
            this.squareElem.textContent = ingredients[this.name].square;
        }
    }

    ingredientPlus() {
        this.ingredientChange(Math.min(this.volume + 0.3, 7.5));
    }

    ingredientMinus() {
        this.ingredientChange(Math.max(this.volume - 0.3, 0));
    }

    ingredientInput() {
        this.ingredientChange(this.volumeElem.valueAsNumber);
    }

    ingredientChange(volume) {
        if(Number.isNaN(volume)){
            volume = 0;
        }
        this.volume = volume;
        if (this.volume == 0) {
            delete drinkElems['__custom__'].ingredients[this.name];
        } else {
            drinkElems['__custom__'].ingredients[this.name] = this.volume;
        }
        this.volumeElem.valueAsNumber = this.volume;

        drinkElems['__custom__'].updateEmpty();
        drinkElems['__custom__'].updateIngredients();
    }
}
customElements.define('ingredient-item', IngredientItem);



function statusClick() {
    if (orderState == 2) {
        let msg = {
            uuid: uuid,
            type: "pour",
            name: queuedDrink.name,
            ingredients: queuedDrink.ingredients,
            carbonation: queuedDrink.carbonation,
            outlet: queuedDrink.outlet
        };
        socket.send(JSON.stringify(msg));
    } else if (orderState == 3) {
        let msg = {
            uuid: uuid,
            type: "cancel"
        };
        socket.send(JSON.stringify(msg));
    }
}

function decimal(num, place) {
    return Math.round(num * Math.pow(10, place)) / Math.pow(10, place)
}

function setPage(page) {
    pages[page].scrollIntoView({ behavior: "smooth" });
}


class ThemeButton extends HTMLElement {
    constructor(theme) {
        super();

        //let templateColorButton = document.getElementById("template-theme-button").content;
        //this.appendChild(templateDrinkItem.content.cloneNode(true));

        this.theme = theme;

        //this.nameElem = this.querySelector(".theme-button");
        this.textContent = this.theme;

        this.colors = [];

        // let gradient = "";
        // for (let x in themes[this.theme].css){
        //     gradient += themes[this.theme].css[x] + ", ";
        // }
        // gradient = gradient.substr(0, gradient.length-2);
        // console.log(gradient);

        // this.style.backgroundImage = "linear-gradient(to right, " + gradient + ")";

        this.onclick = () => {
            setTheme(this.theme, true);
        };
    }
}
customElements.define('theme-button', ThemeButton);

/////////////////////////////////////////

var drinksTab = document.getElementById("drinks-tab");
drinksTab.onclick = () => { setPage('drinks') };

var ingredientsTab = document.getElementById("ingredients-tab");
ingredientsTab.onclick = () => { setPage('ingredients') };

var userTab = document.getElementById("user-tab");
userTab.onclick = () => { setPage('user') };

var pageView = document.getElementById("page-view");

var tabBar = document.getElementById("tab-bar");

var drinks = {};
var ingredients = {};

var pages = {};
var lists = {};

/////////////////////////////////////////

pages['drinks'] = document.getElementById("drinks-page");
lists['drinks'] = document.getElementById("drink-list");
var drinkElems = {};

var templateDrinkItem = document.getElementById("template-drink-item");
var templateIngredientItem = document.getElementById("template-ingredient-item");

var detailElems = {};
detailElems['drinks'] = document.getElementById("detail-drinks");
detailElems['ingredients'] = document.getElementById("detail-ingredients");

var queuePosition = -1;
var queueFront = false;
var makerState = "";
var orderState = -1;

/////////////////////////////////////////

pages['ingredients'] = document.getElementById("ingredients-page");
lists['ingredients'] = document.getElementById("ingredient-list");
var ingredientElems = {};

var ingredientTemplate = document.getElementById("template-ingredient-item");

drinkElems['__custom__'] = new DrinkItem('__custom__', 'ingredients');
drinkElems['__custom__'].nameElem.textContent = 'Custom Drink';
pages['ingredients'].append(drinkElems['__custom__']);

var ingredientInfo = document.getElementById("ingredient-info");
ingredientInfo.onclick = function () {
    ingredientInfo.classList.add("notouch", "transparent");
    lists['ingredients'].classList.remove("notouch", "transparent");
    drinkElems['__custom__'].classList.remove("notouch", "transparent");
}
var ingredientInfoName = document.getElementById("ingredient-info-name");

var ingredientInfoSquare = document.getElementById("ingredient-info-square");
ingredientInfoSquare.onclick = (event)=>{
    event.stopPropagation();
};
ingredientInfoSquare.onblur = (event)=>{
    var msg = {
        uuid: uuid,
        type: "ingredient-square",
        ingredient: ingredientInfoName.textContent,
        square: ingredientInfoSquare.value
    };
    socket.send(JSON.stringify(msg));
};

var ingredientInfoEmpty = document.getElementById("ingredient-info-empty");
ingredientInfoEmpty.onclick = function () {
    event.stopPropagation();
    var msg = {
        uuid: uuid,
        type: "ingredient-empty",
        ingredient: ingredientInfoName.textContent,
        empty: !ingredients[ingredientInfoName.textContent].empty
    };
    socket.send(JSON.stringify(msg));
}

function setIngredientInfoEmpty(empty){
    if(empty && ingredientInfoEmpty.textContent != "Empty"){
        ingredientInfoEmpty.textContent = "Empty";
        ingredientInfoEmpty.style.backgroundColor = "var(--color-neg)";
    }else if(!empty && ingredientInfoEmpty.textContent == "Empty"){
        ingredientInfoEmpty.textContent = "Full";
        ingredientInfoEmpty.style.backgroundColor = "var(--color-pos)";
    }
}


/////////////////////////////////////////

pages['user'] = document.getElementById("user-page");

var userNameInput = document.getElementById("user-name-input");
var userWeightInput = document.getElementById("user-weight-input");
var userMaleButton = document.getElementById("user-male-button");
var userFemaleButton = document.getElementById("user-female-button");

var userDrinks = document.getElementById("user-drinks-value");
var userBAC = document.getElementById("user-bac-value");

var admin = false;
var userAdmin = document.getElementById("user-admin");

userMaleButton.onclick = function () {
    userSex = "male";
    userFemaleButton.classList.remove("active");
    userMaleButton.classList.add("active");
}

userFemaleButton.onclick = function () {
    userSex = "female";
    userMaleButton.classList.remove("active");
    userFemaleButton.classList.add("active");
}

var userUpdate = document.getElementById("user-update");
userUpdate.onclick = function () {
    var msg = {
        uuid: uuid,
        type: "user",
        name: userNameInput.value,
        weight: userWeightInput.valueAsNumber,
        sex: userSex
    };
    socket.send(JSON.stringify(msg));
}

var userSex = "";

const themes = {
    vapor: {
        css: {
            "--color-background": "hsl(170, 100%, 0%)",
            "--color-panel": "hsl(0, 0%, 100%, 10%)",
            "--color-pos": "hsl(170, 100%, 30%)",
            "--color-neg": "hsl(320, 100%, 30%)",
            "--color-a": "hsl(320, 100%, 40%)",
            "--color-b": "hsl(200, 100%, 30%)",
            "--color-c": "hsl(290, 100%, 30%)",
        },
        bokeh:[
            [150, 100, 25],
            [180, 100, 25],
            [210, 100, 25],
            [240, 100, 25],
            [270, 100, 25],
            [300, 100, 25],
            [330, 100, 25],
        ]
    },
    "dark vapor": {
        css: {
            "--color-background": "hsl(170, 100%, 0%)",
            "--color-panel": "hsl(0, 0%, 0%, 35%)",
            "--color-pos": "hsl(170, 100%, 30%)",
            "--color-neg": "hsl(320, 100%, 30%)",
            "--color-a": "hsl(320, 100%, 40%)",
            "--color-b": "hsl(200, 100%, 30%)",
            "--color-c": "hsl(290, 100%, 30%)",
        },
        bokeh:[
            [150, 100, 25],
            [180, 100, 25],
            [210, 100, 25],
            [240, 100, 25],
            [270, 100, 25],
            [300, 100, 25],
            [330, 100, 25],
        ]
    },
    fog: {
        css: {
            "--color-background": "hsl(0, 0%, 0%)",
            "--color-panel": "hsl(0, 0%, 100%, 10%)",
            "--color-pos": "hsl(0, 0%, 40%)",
            "--color-neg": "hsl(0, 0%, 10%)",
            "--color-a": "hsl(0, 0%, 20%)",
            "--color-b": "hsl(0, 0%, 30%)",
            "--color-c": "hsl(0, 0%, 40%)",
        },
        bokeh:[
            [0, 0, 40],
            [0, 0, 30],
            [0, 0, 20],
            [0, 0, 10],
        ]
    },
};


const themeButtons = {};

let themeList = document.getElementById('user-theme-list');
for (let x in themes) {
    themeButtons[x] = new ThemeButton(x);
    themeList.append(themeButtons[x]);
}

const windowWidth = window.innerWidth;
const windowHeight = window.innerHeight;


function setTheme(x, store) {
    theme = x;
    for (let i in themeButtons) {
        themeButtons[i].classList.remove('active');
    }
    if(themes[x] == null){
        x = Object.keys(themes)[0];
    }

    themeButtons[x].classList.add('active');
    
    for (let prop in themes[x].css) {
        document.documentElement.style.setProperty(prop, themes[x].css[prop]);
    }

    paintBackground();

    if (store) {
        localStorage.setItem('theme', x);
    }
}

var theme = localStorage.getItem('theme');
if (theme == null) {
    theme = "vapor";
    localStorage.setItem('theme', theme);
}


////////////////////////////////////////////////////////////////

var statusBase = document.getElementById("status-bar");

var statusQueue = document.getElementById("status-queue");
var statusState = document.getElementById("status-state");
var statusConnection = document.getElementById("status-connection");

var statusDrink = document.getElementById("status-drink");
var statusOutlet = document.getElementById("status-outlet");

var statusButton = document.getElementById("status-button");
statusButton.onclick = statusClick;

var queuedDrink = {
    name: "",
    ingredients: {},
    outlet: "",
    carbonation: 0
};

var statusBaseAnimation = new Animation();

////////////////////////////////////////////////////////////////

pageView.onscroll = pageScrolled;

function pageScrolled() {
    let scroll = pageView.scrollLeft;
    let x = pageView.scrollLeft / windowWidth * 100;
    tabBar.style.transform = "translateX(" + x + "%)";
    //background.style.transform = "translateX(" + -x*0.2 + "%)";

    if (scroll < windowWidth * 0.5) {
        if (currentPage != 0) {
            currentPage = 0;
            drinksTab.classList.add("selected");
            ingredientsTab.classList.remove("selected");
            userTab.classList.remove("selected");
        }
    } else if (scroll < windowWidth * 1.5) {
        if (currentPage != 1) {
            currentPage = 1;
            drinksTab.classList.remove("selected");
            ingredientsTab.classList.add("selected");
            userTab.classList.remove("selected");
        }
    } else {
        if (currentPage != 2) {
            currentPage = 2;
            drinksTab.classList.remove("selected");
            ingredientsTab.classList.remove("selected");
            userTab.classList.add("selected");
        }
    }
};

var currentPage = 0;

////////////////////////////////////////////////////////////////

var socket = null;
var socketConnected = false;
var socketAttempts = 0;

var uuid = localStorage.getItem('uuid');
if (uuid == null) {

    let array = new Uint8Array(16);
    self.crypto.getRandomValues(array);
    var uuid = "";
    for (let i = 0; i < 16; i++) {
        if (i == 4 || i == 6 || i == 8 || i == 10) {
            uuid += "-";
        }
        uuid += array[i].toString(16);
    };

    localStorage.setItem('uuid', uuid)
    console.log("new user: " + uuid);
}

var bigVH = 0;
var background = document.getElementById('background');

function paintBackground() {
    if (document.hidden) {
        return;
    }

    let offscreenCanvas = document.createElement('canvas');
    offscreenCanvas.width = background.width;
    offscreenCanvas.height = background.height;
    let ctx = offscreenCanvas.getContext('2d');

    let grd = ctx.createLinearGradient(0, 0, 0, background.height);
    grd.addColorStop(0, "rgba(10, 10, 10, 0.5)");
    grd.addColorStop(1, "rgba(0, 0, 0, 0.5)");
    ctx.fillStyle = grd;
    ctx.fillRect(0, 0, background.width, background.height);

    let bokehCount = 200;
    let points = [];
    for(let i=0; i<bokehCount; i++){
        let x = Math.random() * background.width;
        let y = Math.random() * background.height;
        let radius = Math.random() * 40 + 10;
        let color = themes[theme].bokeh[Math.floor(Math.random()*themes[theme].bokeh.length)];
        points.push({x, y, radius, color});
    }

    for (let i = 0; i < points.length; i++) {
        let {x, y, radius, color} = points[i];
        let grd = ctx.createRadialGradient(x, y, 0, x, y, radius);
        grd.addColorStop(0, `hsla(${color[0]}, ${color[1]}%, ${color[2]}%, 0.5)`);
        grd.addColorStop(1, `hsla(${color[0]}, ${color[1]}%, ${color[2]}%, 0)`);
        ctx.fillStyle = grd;
        ctx.beginPath();
        ctx.arc(x, y, radius, 0, Math.PI * 2);
        ctx.fill();
    }

    let visibleCtx = background.getContext('2d');
    visibleCtx.clearRect(0, 0, background.width, background.height);
    visibleCtx.drawImage(offscreenCanvas, 0, 0);
}

function animateBackground() {
    if (document.hidden) {
        return;
    }

    let context = background.getContext("2d", { alpha: false });
    let ratio = window.devicePixelRatio;
    let width = window.innerWidth * ratio;
    let height = window.innerHeight * ratio;
    background.width = width;
    background.height = height;

    let size = height * 0.25;
    let bokehCount = 200;
    for(let i=0; i<bokehCount; i++){
        let x = (Math.random() * (width + (size*2))) - size;
        let y = (Math.random() * (height + (size*2))) - size;
        let color = themes[theme].bokeh[Math.floor(Math.random()*themes[theme].bokeh.length)];
        let gradient = context.createRadialGradient(x, y, 0, x, y, size);
        gradient.addColorStop(0, `hsla(${color[0]}, ${color[1]}%, ${color[2]}%, 0.5)`);
        gradient.addColorStop(1, `hsla(${color[0]}, ${color[1]}%, ${color[2]}%, 0)`);
        context.fillStyle = gradient;
        context.fillRect(0, 0, width, height);
    }
}

window.onload = (event) => {
    setTheme(theme, false);
    socketInit();
    bigVH = background.clientHeight * 0.01;
};

window.oncontextmenu = function(event) {
    // event.preventDefault();
    // event.stopPropagation();
    // return false;
};

// window.addEventListener('beforeinstallprompt', function(event) {
//     // Prevent the mini-infobar from appearing on mobile
//     event.preventDefault();
//     // Optionally, store the event for later use
//     // window.deferredPrompt = event;
//     // Update UI to notify the user they can install the PWA
//     // Show your own custom install button if desired
// });
