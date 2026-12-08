package com.krishivaani.service;

import com.krishivaani.entity.Order;
import com.krishivaani.repository.OrderRepository;
import com.krishivaani.exception.ResourceNotFoundException;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Set;

@Service
public class OrderService {

    @Autowired
    private OrderRepository orderRepository;

    // Place a new order
    public Order saveOrder(Order order) {

        if (order.getStatus() == null || order.getStatus().isBlank()) {
            order.setStatus("PENDING");
        }

        return orderRepository.save(order);
    }

    // Get all orders
    public List<Order> getAllOrders() {
        return orderRepository.findAll();
    }

    // Get order by ID
    public Order getOrderById(Long id) {

        return orderRepository.findById(id)
                .orElseThrow(() ->
                        new ResourceNotFoundException(
                                "Order with ID " + id + " not found"));
    }

    // Update order status with validation
    public Order updateOrderStatus(Long id, String status) {

        Order order = orderRepository.findById(id)
                .orElseThrow(() ->
                        new ResourceNotFoundException(
                                "Order with ID " + id + " not found"));

        if (status == null || status.isBlank()) {
            throw new IllegalArgumentException("Status cannot be empty");
        }

        String newStatus = status.trim().toUpperCase();

        Set<String> validStatuses = Set.of(
                "PENDING",
                "CONFIRMED",
                "READY_FOR_PICKUP",
                "COMPLETED",
                "CANCELLED"
        );

        if (!validStatuses.contains(newStatus)) {
            throw new IllegalArgumentException("Invalid order status");
        }

        String currentStatus = order.getStatus();

        if (currentStatus == null || currentStatus.isBlank()) {
            currentStatus = "PENDING";
        }

        boolean allowed = switch (currentStatus) {

            case "PENDING" ->
                    newStatus.equals("CONFIRMED")
                    || newStatus.equals("CANCELLED");

            case "CONFIRMED" ->
                    newStatus.equals("READY_FOR_PICKUP")
                    || newStatus.equals("CANCELLED");

            case "READY_FOR_PICKUP" ->
                    newStatus.equals("COMPLETED");

            default -> false;
        };

        if (!allowed) {
            throw new IllegalArgumentException(
                    "Cannot change status from "
                    + currentStatus + " to " + newStatus);
        }

        order.setStatus(newStatus);

        return orderRepository.save(order);
    }

    // Delete order
    public void deleteOrder(Long id) {

        if (!orderRepository.existsById(id)) {
            throw new ResourceNotFoundException(
                    "Order with ID " + id + " not found");
        }

        orderRepository.deleteById(id);
    }

    // Get orders by buyer name
    public List<Order> getOrdersByBuyer(String buyerName) {
        return orderRepository.findByBuyerName(buyerName);
    }

    // Get orders by crop ID
    public List<Order> getOrdersByCrop(Long cropId) {
        return orderRepository.findByCropId(cropId);
    }
}