import { apiRequest } from './api'

export async function authorize(){
    return apiRequest('/google/authorize', {method: 'GET'});
}