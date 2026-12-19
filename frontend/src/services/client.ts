import { apiRequest } from './api';

export interface ClientRequest{
    primary_name: string,
    spouse_name: string,
    tax_year: string,
    email: string
}

export interface ClientResponse{
    id: string;
    primary_name: string;
    spouse_name: string;
    tax_year: string;
    created_at: string;
    picture_path: string
}

const API_BASE_URL = import.meta.env.VITE_TAX_DOC_API_ENDPOINT || '/api/v1'

export async function getClients(): Promise<ClientResponse[]> {
    return apiRequest('/clients', {method: 'GET'});
}

export async function getClientById(client_id: string){
    return apiRequest(`/clients/${client_id}`, {method: 'GET'});
}

export async function createClient(payload: ClientRequest) {
    const url = `${API_BASE_URL}/clients`
    const response = await fetch(url, {
        method: 'POST',
        headers:{
            'Content-type': "application/json"
        },
        body: JSON.stringify(payload)
    })

    if(!response.ok){
        const errMessage = await response.json().catch(() => ({}))
        throw new Error(errMessage.detail || 'Failed to create a client (Status: ${response.status})')
    }
    return response.json()
}

export async function uploadClientPicture(client_id: string, picture: File) {
    var payload = new FormData()
    payload.append("picture", picture)

    const url = `${API_BASE_URL}/clients/${client_id}/picture`
    const response = await fetch(url, {
        method: 'POST',
        body: payload
    })

    if(!response.ok){
        const errMessage = await response.json().catch(() => ({}))
        throw new Error(errMessage.detail || 'Failed to upload client profile picture (Status: ${response.status})')
    }
    return response.json()
}

export async function deleteClient(client_id: string) {
    const url = `${API_BASE_URL}/clients/${client_id}`
    const response = await fetch(url,{
        method: 'DELETE',
    })

    if(!response.ok){
        const errMessage = await response.json().catch(() => ({}))
        throw new Error(errMessage.detail || 'Failed to delete a client (Status: ${response.status})')
    }
}