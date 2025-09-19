export function addCampaign(campaignsDiv, campaignCount) {
    const campaignDiv = document.createElement('div');
    campaignDiv.className = 'campaign';
    campaignDiv.innerHTML = `
    <div style="display: flex; align-items: center; gap: 20px;">
        <div class="mode-buttons">
            <label>
                <input type="radio" name="mode-${campaignCount}" value="inibicao" onclick="setMode('inibicao', this.closest('.campaign'))"> Inibição
            </label>
            <label>
                <input type="radio" name="mode-${campaignCount}" value="self" onclick="setMode('self', this.closest('.campaign'))"> Self
            </label>
            <label>
                <input type="radio" name="mode-${campaignCount}" value="antena" onclick="setMode('antena', this.closest('.campaign'))"> Antena
            </label>
        </div>
        <div class="bg-color-options">
            <label style="color: #24A8AD; margin-right: 10px;">Cor para faixa:</label>
            <label style="margin-right: 10px;">
                <input type="radio" name="bgColor-${campaignCount}" value="preto" style="accent-color: #000000;">
                <span style="color: #808080ff;">Preto</span>
            </label>
            <label style="margin-right: 10px;">
                <input type="radio" name="bgColor-${campaignCount}" value="vermelho" style="accent-color: #9E1030;">
                <span style="color: #9E1030;">Vermelho</span>
            </label>
            <label>
                <input type="radio" name="bgColor-${campaignCount}" value="azul" style="accent-color: #1e90ff;">
                <span style="color: #1e90ff;">Azul</span>
            </label>
        </div>
        <div class="camera-message">
            <label for="cameraMessage-${campaignCount}" style="color: #24A8AD;"></label>
            <input type="text" name="cameraMessage" id="cameraMessage-${campaignCount}" maxlength="35" placeholder="Mensagem para exibir na câmera" style="width: 220px;">
        </div>
    </div>
    <input type="text" name="campaignName" placeholder="Nome da Campanha" required>
    <div class="ads">
        <div class="button-group">
            <button type="button" class="addAd">Adicionar Anúncio</button>
            <button type="button" class="removeCampaign">Remover Campanha</button>
            <button type="button" class="saveCampaign">Salvar Campanha</button>
        </div>
        <div class="adContainer"></div>
    </div>
    `;
    campaignsDiv.appendChild(campaignDiv);

    // Adicionar listener para atualizar dropdowns ao mudar o modo
    const modeRadios = campaignDiv.querySelectorAll('input[name^="mode-"]');
    modeRadios.forEach(radio => {
        radio.addEventListener('change', function () {
            const selectedMode = campaignDiv.querySelector('input[name^="mode-"]:checked').value;
            campaignDiv.querySelectorAll('.ad').forEach(adDiv => {
                fillMediaDropdownsByMode(selectedMode, adDiv);
            });
        });
    });

    // Funcionalidade para o botão "Salvar Campanha"
    campaignDiv.querySelector('.saveCampaign').addEventListener('click', function () {
        const campaignName = campaignDiv.querySelector('input[name="campaignName"]').value;
        const selectedMode = campaignDiv.querySelector('input[name^="mode-"]:checked').value;
        const cameraMessage = campaignDiv.querySelector('input[name="cameraMessage"]').value;
        const ads = Array.from(campaignDiv.querySelectorAll('.ad')).map(ad => {
            const media = Array.from(ad.querySelectorAll('select')).map(select => select.value);
            return { media };
        });
        const selectedBgColor = campaignDiv.querySelector(`input[name="bgColor-${campaignCount}"]:checked`)?.value;

        let bgColorBGR = '28,28,28';
        if (selectedBgColor === 'azul') {
            bgColorBGR = '255,191,0';
        } else if (selectedBgColor === 'vermelho') {
            bgColorBGR = '0,0,255';
        } else if (selectedBgColor === 'preto') {
            bgColorBGR = '28,28,28';
        }

        if (!campaignName) {
            alert('Por favor, insira um nome para a campanha.');
            return;
        }

        // Verificar se já existe campanha com esse nome
        fetch('/campaigns/list_campaigns')
            .then(response => response.json())
            .then(campaigns => {
                if (campaigns.some(c => c.name === campaignName)) {
                    alert("Campanhas devem ter um nome único");
                    return;
                }

                // Se não existe, prossegue com o fetch para salvar
                const campaignData = {
                    name: campaignName,
                    mode: selectedMode,
                    mensagem: cameraMessage,
                    ads: ads,
                    bg_color: bgColorBGR
                };

                fetch('/campaigns/save_campaign', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify(campaignData),
                })
                    .then(response => response.json())
                    .then(body => {
                        alert("Campanha salva com sucesso.");
                    })
                    .catch(error => {
                        console.error('Erro ao salvar a campanha:', error);
                    });
            });
    });

    return campaignDiv;
}
function loadMediaOptions(campaignName, campaignElem) {
    Promise.all([
        fetch(`/campaigns/media_files/${encodeURIComponent(campaignName)}`).then(r => r.json()),
        fetch('/campaigns/uploads/list').then(r => r.json())
    ])
    .then(([data, uploadData]) => {
        const mediaFiles = data.media_files || [];
        const allModeMedia = data.all_mode_media || [];
        const tags = data.tags || {};
        const uploadFolderFiles = uploadData.files || [];
        // Filtra apenas mídias que existem localmente
        const validMediaFiles = mediaFiles.filter(file => uploadFolderFiles.includes(file));
        const validAllModeMedia = allModeMedia.filter(file => uploadFolderFiles.includes(file));

        const dropdowns = campaignElem.querySelectorAll('.media-dropdown');
        dropdowns.forEach(dropdown => {
            dropdown.innerHTML = '<option value="">Nenhuma</option>';
            validMediaFiles.forEach(file => {
                const displayName = tags[file] ? `tag: ${tags[file]}` : file;
                const option = document.createElement('option');
                option.value = file;
                option.textContent = displayName;
                dropdown.appendChild(option);
            });
        });
    })
    .catch(error => {
        console.error('Erro ao carregar mídias:', error);
    });
}

// Chamar a função ao carregar a página
document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.campaign').forEach(campaignElem => {
        const campaignName = campaignElem.dataset.campaignName;
        loadMediaOptions(campaignName, campaignElem);
    });
});

// fetch('/gallery/media_files')
 //   .then(response => response.json())
//  .then(data => {
   //     const mediaFiles = data.media_files; // array
    //    const tags = data.tags || {};
    //    const dropdowns = document.querySelectorAll('.media-dropdown');
     //   dropdowns.forEach(dropdown => {
     //       dropdown.innerHTML = '<option value="">Nenhuma</option>';
      //      mediaFiles.forEach(file => {
      //          const displayName = tags[file] ? `tag: ${tags[file]}` : file;
      //          const option = document.createElement('option');
      //          option.value = file;
      //          option.textContent = displayName;
      //          dropdown.appendChild(option);
      //      });
     //   });
  //  });

function fillMediaDropdownsByMode(mode, adCloneElement) {
    fetch(`/campaigns/media_files_by_mode/${mode}`)
        .then(response => response.json())
        .then((data) => {
            const mediaFiles = data.media_files || [];
            const dropdowns = adCloneElement.querySelectorAll('.media-dropdown');
            dropdowns.forEach(dropdown => {
                dropdown.innerHTML = '<option value="">Nenhuma</option>';
                mediaFiles.forEach(media => {
                    const filename = media.filename || media;
                    dropdown.innerHTML += `<option value="${filename}">${filename}</option>`;
                });
            });
        });
}

fetch('/associations/get_associations')
    .then(response => response.json())
    .then(associations => {
        const assocList = associations.associations || [];
        // Exemplo de uso correto:
        const existe = assocList.some(assoc => assoc.machine_ip === '192.168.0.101');
        // existe será true se houver algum assoc com esse IP
    });

function removeAssociation(campaignName, machineToken) {
    fetch('/associations/remove_association', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ campaign_name: campaignName, machine_token: machineToken })
    })
    .then(response => response.json())
    .then(data => {
        alert(data.message);
        // Atualize a interface se necessário
    })
    .catch(error => {
        alert('Erro ao remover associação: ' + error);
    });
}

