import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "@tanstack/react-router"

import {
  type LoginIn,
  type AuthGetProfileResponse,
  type UserCreate,
  AuthService,
} from "@/client"
import { handleError } from "@/utils"
import useCustomToast from "./useCustomToast"

const isLoggedIn = () => {
  return localStorage.getItem("access_token") !== null
}

const useAuth = () => {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()

  const { data: user } = useQuery<AuthGetProfileResponse | null, Error>({
    queryKey: ["currentUser"],
    queryFn: AuthService.getProfile,
    enabled: isLoggedIn(),
  })

  const signUpMutation = useMutation({
    mutationFn: (data: UserCreate) =>
      AuthService.register({ requestBody: data }),
    onSuccess: () => {
      navigate({ to: "/login" })
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["users"] })
    },
  })

  const login = async (data: LoginIn) => {
    const response = await AuthService.login({ requestBody: data })
    localStorage.setItem("access_token", response.access_token)
  }

  const loginMutation = useMutation({
    mutationFn: login,
    onSuccess: () => {
      navigate({ to: "/" })
    },
    onError: handleError.bind(showErrorToast),
  })

  const logout = () => {
    localStorage.removeItem("access_token")
    navigate({ to: "/login" })
  }

  const hasPermission = (key: string): boolean => {
    if (!user) return false
    if (user.permissions && user.permissions[key] === true) return true
    return false
  }

  return {
    signUpMutation,
    loginMutation,
    logout,
    user,
    hasPermission,
  }
}

export { isLoggedIn }
export default useAuth
